package ai.chesslens.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.webkit.ConsoleMessage;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.ProgressBar;
import android.widget.TextView;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

/**
 * ChessLens on Android.
 *
 * The whole Django application — Stockfish, the analysis pipeline and the
 * explanation layer — runs inside this process under CPython (Chaquopy) and
 * listens on loopback. The WebView loads that loopback server, so the app is the
 * same code as the desktop version, not a re-implementation.
 */
public class MainActivity extends Activity {

    private static final String TAG = "ChessLens";

    /** Set once the embedded server is up; survives activity re-creation. */
    private static volatile int sPort = -1;
    private static volatile String sError = null;
    private static volatile boolean sStarting = false;

    private WebView webView;
    private View loadingPanel;
    private ProgressBar progressBar;
    private TextView statusText;
    private Button retryButton;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        webView = findViewById(R.id.webview);
        loadingPanel = findViewById(R.id.loading_panel);
        progressBar = findViewById(R.id.progress);
        statusText = findViewById(R.id.status);
        retryButton = findViewById(R.id.retry);

        retryButton.setOnClickListener(v -> {
            sError = null;
            showLoading(getString(R.string.status_starting));
            startServer();
        });

        configureWebView();
        startServer();
    }

    // ------------------------------------------------------------------
    // WebView
    // ------------------------------------------------------------------

    private void configureWebView() {
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        // The UI keeps API keys and preferences in localStorage.
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setSupportZoom(false);
        s.setBuiltInZoomControls(false);
        s.setLoadWithOverviewMode(false);
        s.setUseWideViewPort(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.setBackgroundColor(0xFF0F1116);
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage msg) {
                Log.d(TAG, "console: " + msg.message() + " @" + msg.lineNumber());
                return true;
            }
        });

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                String host = uri.getHost();
                // Keep the embedded server in the WebView; send everything else
                // (docs links, chess.com, …) to the real browser.
                if (host != null && (host.equals("127.0.0.1") || host.equals("localhost"))) {
                    return false;
                }
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri));
                } catch (Exception ignored) {
                    // No browser installed — nothing useful left to do.
                }
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                hideLoading();
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request,
                                        android.webkit.WebResourceError error) {
                if (request.isForMainFrame()) {
                    showError("Could not reach the local server: " + error.getDescription());
                }
            }
        });
    }

    // ------------------------------------------------------------------
    // Embedded Python server
    // ------------------------------------------------------------------

    private void startServer() {
        if (sPort > 0) {
            loadApp(sPort);
            return;
        }
        if (sError != null) {
            showError(sError);
            return;
        }
        showLoading(getString(R.string.status_starting));
        synchronized (MainActivity.class) {
            if (sStarting) {
                return;
            }
            sStarting = true;
        }

        Thread worker = new Thread(() -> {
            try {
                if (!Python.isStarted()) {
                    Python.start(new AndroidPlatform(getApplicationContext()));
                }
                PyObject module = Python.getInstance().getModule("chesslens_server");
                PyObject result = module.callAttr(
                        "start",
                        getFilesDir().getAbsolutePath(),
                        getApplicationInfo().nativeLibraryDir
                );
                int port = result.toJava(Integer.class);
                sPort = port;
                runOnUiThread(() -> loadApp(port));
            } catch (Throwable t) {
                Log.e(TAG, "Failed to start the embedded server", t);
                String message = t.getMessage() == null ? t.toString() : t.getMessage();
                sError = message;
                runOnUiThread(() -> showError(message));
            } finally {
                sStarting = false;
            }
        }, "chesslens-server");
        worker.setDaemon(true);
        worker.start();
    }

    private void loadApp(int port) {
        String url = "http://127.0.0.1:" + port + "/";
        Log.i(TAG, "Loading " + url);
        showLoading(getString(R.string.status_loading));
        webView.loadUrl(url);
    }

    // ------------------------------------------------------------------
    // Loading / error UI
    // ------------------------------------------------------------------

    private void showLoading(String text) {
        loadingPanel.setVisibility(View.VISIBLE);
        webView.setVisibility(View.INVISIBLE);
        progressBar.setVisibility(View.VISIBLE);
        retryButton.setVisibility(View.GONE);
        statusText.setText(text);
    }

    private void hideLoading() {
        loadingPanel.setVisibility(View.GONE);
        webView.setVisibility(View.VISIBLE);
    }

    private void showError(String message) {
        loadingPanel.setVisibility(View.VISIBLE);
        webView.setVisibility(View.INVISIBLE);
        progressBar.setVisibility(View.GONE);
        retryButton.setVisibility(View.VISIBLE);
        statusText.setText(getString(R.string.status_failed) + "\n\n" + message);
    }

    // ------------------------------------------------------------------
    // Lifecycle
    // ------------------------------------------------------------------

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.setWebChromeClient(null);
            webView.setWebViewClient(null);
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
