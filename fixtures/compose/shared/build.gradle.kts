plugins {
    kotlin("multiplatform") version "2.2.21"
    kotlin("plugin.compose") version "2.2.21"
    id("org.jetbrains.compose") version "1.9.3"
}

kotlin {
    jvm("desktop")
    iosArm64()
    iosSimulatorArm64()

    targets.withType<org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget>().configureEach {
        this.binaries.framework {
            baseName = "ComposeProbe"
            isStatic = true
        }
    }

    sourceSets {
        commonMain.dependencies {
            implementation(compose.foundation)
            implementation(compose.runtime)
            implementation(compose.ui)
        }
        getByName("desktopMain").dependencies { implementation(compose.desktop.currentOs) }
    }
}

compose.desktop {
    application { mainClass = "qualification.DesktopProbeKt" }
}
