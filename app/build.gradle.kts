import java.io.File
import java.net.URI
plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "br.com.eyemouse"
    compileSdk = 35
    defaultConfig { applicationId = "br.com.eyemouse"; minSdk = 28; targetSdk = 35; versionCode = 10; versionName = "0.6.1-desktop-alpha" }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
dependencies {
    testImplementation("junit:junit:4.13.2")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity:1.10.1")
    implementation("androidx.lifecycle:lifecycle-service:2.8.7")
    implementation("androidx.camera:camera-core:1.4.2")
    implementation("androidx.camera:camera-camera2:1.4.2")
    implementation("androidx.camera:camera-lifecycle:1.4.2")
    implementation("com.google.mediapipe:tasks-vision:0.10.21")
}
val modelFile = layout.projectDirectory.file("src/main/assets/face_landmarker.task").asFile
val fetchModel by tasks.registering {
    outputs.file(modelFile)
    doLast {
        if (!modelFile.exists()) {
            modelFile.parentFile.mkdirs()
            val temp = File(modelFile.parentFile, "face_landmarker.download")
            try {
                val conn = URI("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task").toURL().openConnection()
                conn.connectTimeout = 30000; conn.readTimeout = 60000
                conn.getInputStream().use { input -> temp.outputStream().use { input.copyTo(it) } }
                check(temp.length() > 1000000) { "Modelo incompleto" }
                check(temp.renameTo(modelFile))
            } finally { temp.delete() }
        }
    }
}
tasks.named("preBuild") { dependsOn(fetchModel) }
