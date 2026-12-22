package ir.rokan.app

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import android.content.Intent
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream

class MainActivity : FlutterActivity() {
    private var pending: MethodChannel.Result? = null
    private val photoRequest = 1501
    private val cameraRequest = 1801
    private var permissionResult: MethodChannel.Result? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "rokan/camera-permission")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "settings" -> try {
                        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
                        result.success(null)
                    } catch (_: Exception) {
                        result.error("unavailable", null, null)
                    }
                    "request" -> when {
                        permissionResult != null -> result.error("busy", null, null)
                        checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED ->
                            result.success(true)
                        else -> try {
                            permissionResult = result
                            requestPermissions(arrayOf(Manifest.permission.CAMERA), cameraRequest)
                        } catch (_: Exception) {
                            permissionResult = null
                            result.error("unavailable", null, null)
                        }
                    }
                    else -> result.notImplemented()
                }
            }
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "rokan/profile-photo")
            .setMethodCallHandler { call, result ->
                when {
                    call.method != "pick" -> result.notImplemented()
                    pending != null -> result.error("busy", null, null)
                    else -> {
                        pending = result
                        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                            addCategory(Intent.CATEGORY_OPENABLE)
                            type = "image/*"
                            putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("image/jpeg", "image/png", "image/webp"))
                        }
                        try {
                            startActivityForResult(intent, photoRequest)
                        } catch (_: Exception) {
                            pending = null
                            result.error("unavailable", null, null)
                        }
                    }
                }
            }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, results: IntArray) {
        if (requestCode != cameraRequest) {
            super.onRequestPermissionsResult(requestCode, permissions, results)
            return
        }
        val result = permissionResult
        permissionResult = null
        result?.success(permissions.firstOrNull() == Manifest.permission.CAMERA &&
            results.firstOrNull() == PackageManager.PERMISSION_GRANTED)
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode != photoRequest) {
            super.onActivityResult(requestCode, resultCode, data)
            return
        }
        val result = pending ?: return
        pending = null
        val uri = data?.data
        if (resultCode != Activity.RESULT_OK || uri == null) {
            result.success(null)
            return
        }
        Thread {
            try {
                require(uri.scheme == "content")
                val bytes = requireNotNull(contentResolver.openInputStream(uri)).use { input ->
                    val out = ByteArrayOutputStream()
                    val buffer = ByteArray(16384)
                    while (true) {
                        val count = input.read(buffer)
                        if (count < 0) break
                        require(out.size() + count <= 6 * 1024 * 1024)
                        out.write(buffer, 0, count)
                    }
                    out.toByteArray()
                }
                runOnUiThread { result.success(bytes) }
            } catch (_: Exception) {
                runOnUiThread { result.error("invalid_image", null, null) }
            }
        }.start()
    }
}
