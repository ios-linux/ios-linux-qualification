package qualification

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.text.BasicText
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.window.ComposeUIViewController
import kotlinx.cinterop.ExperimentalForeignApi
import platform.UIKit.UIViewController

@OptIn(ExperimentalForeignApi::class)
fun makeReferenceController(onComposed: () -> Unit): UIViewController = ComposeUIViewController {
    Box(
        modifier = Modifier.fillMaxSize().background(Color(0xFF85D1B2)),
        contentAlignment = Alignment.Center,
    ) {
        BasicText("Compose reference 42")
    }
    LaunchedEffect(Unit) { onComposed() }
}
