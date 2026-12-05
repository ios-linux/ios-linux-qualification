#!/usr/bin/env bash
set -euo pipefail

disable_mesa_cache=0
disable_mtlvk_cache=0
for arg in "$@"; do
  case "$arg" in
    --disable-mesa-cache) disable_mesa_cache=1 ;;
    --disable-mtlvk-cache) disable_mtlvk_cache=1 ;;
    *) printf 'Unknown argument: %s\n' "$arg" >&2; exit 2 ;;
  esac
done

base=$RUNNER_TEMP/mesa-results
mkdir -p "$base"
ulimit -c unlimited
sudo install -m 755 scripts/qualification/mesa-capture.sh /usr/local/bin/mesa-capture
sudo install -d -m 700 /mnt/mesa-faults
old=$(cat /proc/sys/kernel/core_pattern)
limit=$(cat /proc/sys/kernel/core_pipe_limit)
trap 'sudo sysctl -qw "kernel.core_pattern=$old" "kernel.core_pipe_limit=$limit"' EXIT
sudo sysctl -qw 'kernel.core_pattern=|/usr/local/bin/mesa-capture %P %I' kernel.core_pipe_limit=8
shopt -s nullglob
sys=(/usr/share/vulkan/icd.d/lvp_icd*.json)
mapfile -t bundled < <(find "$X86SIM_CI_DIR/appimage" -path '*/lavapipe/lvp_icd.json')
[[ ${#sys[@]} == 1 && ${#bundled[@]} == 1 ]]
order=(system bundled)
(( REP % 2 )) || order=(bundled system)
if [[ -n "$MESA_VER" ]]; then
  [[ "$MESA_VER" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$MESA_SHA" =~ ^[0-9a-f]{64}$ ]]
  sudo apt-get install -y meson ninja-build bison flex glslang-tools llvm-20-dev libpolly-20-dev python3-mako python3-yaml python3-packaging patchelf libdrm-dev libzstd-dev zlib1g-dev
  PATH=/usr/bin:$PATH LLVM_CONFIG=llvm-config-20 bash .deps/x86sim/build/lavapipe.sh "$RUNNER_TEMP/custom-lvp"
  order+=(custom)
fi
unset VK_ICD_FILENAMES VK_ADD_DRIVER_FILES MESA_SHADER_CACHE_DISABLE MESA_GLSL_CACHE_DISABLE LP_NUM_THREADS
if (( disable_mesa_cache )); then
  export MESA_SHADER_CACHE_DISABLE=true
fi
[[ "$THREADS" == unset ]] || export LP_NUM_THREADS="$THREADS"
export MTLVK_DIAGNOSTICS=1
cache_files() {
  printf 'MESA_SHADER_CACHE_DIR=%s\nMESA_SHADER_CACHE_DISABLE=%s\n' \
    "$MESA_SHADER_CACHE_DIR" "${MESA_SHADER_CACHE_DISABLE:-unset}"
  find "$MESA_SHADER_CACHE_DIR" -type f -printf '%P %s\n' | LC_ALL=C sort
  printf 'MTLVK_PIPELINE_CACHE=%s\n' "$MTLVK_PIPELINE_CACHE"
  find "$pipeline_dir" -type f -printf '%P %s\n' | LC_ALL=C sort
}

failed=0
for driver in "${order[@]}"; do
  case "$driver" in
    system) export VK_DRIVER_FILES=${sys[0]}; ver=25.2.8; dso=$(dpkg -L mesa-vulkan-drivers:amd64 | awk '/\/libvulkan_lvp.so$/{print}');;
    bundled) export VK_DRIVER_FILES=${bundled[0]}; ver=26.2.5; dso=$(dirname "$VK_DRIVER_FILES")/libvulkan_lvp.so;;
    custom) export VK_DRIVER_FILES=$RUNNER_TEMP/custom-lvp/lvp_icd.json; ver=$MESA_VER; dso=$RUNNER_TEMP/custom-lvp/libvulkan_lvp.so;;
  esac
  id=$(readelf -n "$dso" | awk '/Build ID:/{print $NF}')
  [[ -n "$id" ]]
  pipeline_dir=$RUNNER_TEMP/pipelines-$driver
  export MESA_SHADER_CACHE_DIR=$RUNNER_TEMP/shaders-$driver MTLVK_PIPELINE_CACHE=$pipeline_dir
  if (( disable_mtlvk_cache )); then
    export MTLVK_PIPELINE_CACHE=0
  fi
  mkdir "$MESA_SHADER_CACHE_DIR" "$pipeline_dir"
  for phase in cold warm; do
    leg=$base/$driver-$phase
    mkdir "$leg"
    export X86SIM_CACHE=$RUNNER_TEMP/cache-$driver-$phase
    mkdir "$X86SIM_CACHE"
    cache_files > "$leg/cache-before.txt"
    if [[ "$phase" == warm ]] && (( ! disable_mesa_cache )); then
      payload=$(find "$MESA_SHADER_CACHE_DIR" -type f -size +0c ! -name index -print -quit)
      if [[ -z "$payload" ]]; then
        echo "no Mesa shader cache payload from cold; collecting warm leg without a Mesa disk seed" >> "$leg/invalid.txt"
        failed=1
      fi
    fi
    if [[ "$phase" == warm ]] && (( ! disable_mtlvk_cache )); then
      payload=$(find "$pipeline_dir" -type f -size +0c \
        \( -path '*/translations/*' -o -path '*/renders/*' -o -regex '.*/pipelines-[0-9a-f]+' \) -print -quit)
      if [[ -z "$payload" ]]; then
        echo "no Metal2Vulkan cache artifacts from cold; collecting warm leg without a runtime disk seed" >> "$leg/invalid.txt"
        failed=1
      fi
    fi
    if pgrep -x mtlvk >/dev/null; then echo "previous renderer still active"; exit 1; fi
    cp "$RUNNER_TEMP/compose-evidence/x86sim-build.json" "$leg/x86sim-build.json"
    marker=$(mktemp "$leg/.renderer-marker.XXXXXX")
    bash scripts/qualification/x86sim-compose-qualification.sh run "$leg" "$RUNNER_TEMP/compose-app" 1 "$QUALIFICATION_SECONDS" || failed=1
    find "$X86SIM_CACHE" "$X86SIM_DATA" -newer "$marker" -name 'mtlvk*.log' -exec grep -hE '^mtlvk (diag|progress):' {} + > "$leg/renderer.txt" || true
    rm -f -- "$marker"
    expected_threads=None
    [[ "$THREADS" == unset ]] || expected_threads="Some(\"$THREADS\")"
    grep -F "mapped=$(realpath "$dso") build_id=$id" "$leg/renderer.txt" >/dev/null &&
      grep -F "manifest=Some(\"$VK_DRIVER_FILES\")" "$leg/renderer.txt" | grep -F "threads=$expected_threads" | grep -F "$ver" >/dev/null || failed=1
    # Only one device exists on this disposable runner. Exit 3 can occur on root-owned Darling overlay workdir.
    timeout 60 x86sim stop compose-1 >/dev/null 2>&1 || true
    timeout 120 x86sim device delete compose-1 --stop || {
      sudo rm -rf "$X86SIM_DATA"/var/device-*-compose-1 "$X86SIM_DATA"/devices/compose-1
    }
    sudo find /mnt/mesa-faults -name '*.stack' -exec mv -t "$leg" {} +
    sudo chown -R "$(id -u):$(id -g)" "$leg"
    cache_files > "$leg/cache-after.txt"
    stacks=("$leg"/*.stack); (( ${#stacks[@]} == 0 )) || failed=1
  done
done
exit "$failed"
