plugins { kotlin("multiplatform") }
val inputs = file("src/nativeInterop/cinterop")
val staged = file(System.getenv("XTOOL_WORK"))
kotlin {
    listOf(iosArm64(), iosSimulatorArm64()).forEach { t ->
        listOf("pair", "apple").forEach { binding ->
            t.compilations.getByName("main").cinterops.create(binding) {
                definitionFile.set(inputs.resolve("$binding.def"))
                compilerOpts("-I$inputs")
                if (binding == "apple") compilerOpts("-fmodules", "-fblocks",
                    "-fmodules-cache-path=${staged.resolve("modules")}")
                extraOpts("-libraryPath", staged.resolve(t.konanTarget.name).absolutePath)
            }
        }
    }
}
