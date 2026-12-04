plugins {
    kotlin("multiplatform") version "2.2.21"
    kotlin("plugin.compose") version "2.2.21"
    id("org.jetbrains.compose") version "1.9.3"
}

val qualificationCInterop = providers.gradleProperty("qualificationCInterop").orNull == "true"
val qualificationCInteropKlib = providers.gradleProperty("qualificationCInteropKlib").orNull

kotlin {
    jvm("desktop")
    iosArm64()
    iosSimulatorArm64()

    targets.withType<org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget>().configureEach {
        this.binaries.framework {
            baseName = "ComposeProbe"
            isStatic = true
        }
        if (qualificationCInterop) {
            compilations.getByName("main").cinterops.create("qualificationNative") {
                val headers = project.file("src/nativeInterop/cinterop")
                definitionFile.set(headers.resolve("qualification.def"))
                compilerOpts("-I${headers.absolutePath}")
            }
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation(compose.foundation)
            implementation(compose.runtime)
            implementation(compose.ui)
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
        getByName("desktopMain").dependencies { implementation(compose.desktop.currentOs) }
        if (qualificationCInterop) {
            getByName("iosArm64Main").kotlin.srcDir("src/qualificationInterop/kotlin")
            getByName("iosSimulatorArm64Main").kotlin.srcDir("src/qualificationInterop/kotlin")
        }
        if (qualificationCInteropKlib != null) {
            getByName("iosArm64Main").apply {
                kotlin.srcDir("src/qualificationInterop/kotlin")
                dependencies { implementation(files(qualificationCInteropKlib)) }
            }
        }
    }
}

compose.desktop {
    application { mainClass = "qualification.DesktopProbeKt" }
}
