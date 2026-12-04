package qualification

import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.window.ComposeUIViewController
import kotlinx.cinterop.ExperimentalForeignApi
import platform.UIKit.UIViewController

@OptIn(ExperimentalForeignApi::class)
fun makeReferenceController(onComposed: () -> Unit): UIViewController = ComposeUIViewController {
    ProbeContent()
    LaunchedEffect(Unit) { onComposed() }
}
