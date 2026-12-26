package com.aiosssaws.nexusos

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.os.Bundle
import android.os.Message
import android.view.ViewGroup
import android.webkit.PermissionRequest
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.webkit.WebViewAssetLoader

/**
 * Nexus OS for Conrain MP3 -- Android shell.
 *
 * Bundled nexus-os/ + salvage/ assets are served on the https origin
 * https://appassets.androidplatform.net/assets/ via WebViewAssetLoader,
 * so the Nexus OS pages behave like a real website: the embedded
 * NexusCord iframe (live at nexus-production-0f25f4ec.up.railway.app)
 * gets a proper cross-origin context for sign-in, chat and voice.
 *
 * "Open live" (target=_blank) links are handed to the system browser.
 */
class MainActivity : Activity() {

    private lateinit var web: WebView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        web = findViewById(R.id.web)

        val assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false // Music app audio
            mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
        }

        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(
                view: WebView?,
                request: WebResourceRequest?
            ): WebResourceResponse? =
                assetLoader.shouldInterceptRequest(request!!.url)

            override fun shouldOverrideUrlLoading(
                view: WebView?,
                request: WebResourceRequest?
            ): Boolean {
                val url = request?.url?.toString() ?: return false
                // Main-frame navigations leaving the bundled OS (e.g. external
                // links user taps) go to the system browser. Subframe loads
                // (the NexusCord iframe) are untouched.
                if (request.isForMainFrame &&
                    !url.startsWith("https://appassets.androidplatform.net")
                ) {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    return true
                }
                return false
            }
        }

        web.webChromeClient = object : WebChromeClient() {
            // Grant mic/camera to web content (NexusCord voice/video).
            override fun onPermissionRequest(request: PermissionRequest?) {
                request?.grant(request.resources)
            }

            // target=_blank (e.g. NexusCord "Open live") -> system browser.
            override fun onCreateWindow(
                view: WebView?,
                isDialog: Boolean,
                isUserGesture: Boolean,
                resultMsg: Message?
            ): Boolean {
                val popup = WebView(view!!.context)
                popup.webViewClient = object : WebViewClient() {
                    override fun onPageStarted(
                        v: WebView?,
                        url: String?,
                        favicon: Bitmap?
                    ) {
                        if (!url.isNullOrBlank()) {
                            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                            (v?.parent as? ViewGroup)?.removeView(v)
                            v?.destroy()
                        }
                    }
                }
                val transport = resultMsg!!.obj as WebView.WebViewTransport
                transport.webView = popup
                resultMsg.sendToTarget()
                return true
            }
        }

        // Runtime permissions for NexusCord voice/video.
        val needed = arrayOf(
            Manifest.permission.RECORD_AUDIO,
            Manifest.permission.CAMERA
        ).filter {
            checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED
        }
        if (needed.isNotEmpty()) {
            requestPermissions(needed.toTypedArray(), 42)
        }

        web.loadUrl("https://appassets.androidplatform.net/assets/nexus-os/index.html")
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) {
            web.goBack()
        } else {
            super.onBackPressed()
        }
    }

    override fun onDestroy() {
        if (::web.isInitialized) web.destroy()
        super.onDestroy()
    }
}
