package br.com.eyemouse

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.ViewGroup
import android.widget.*
import androidx.core.content.ContextCompat

class MainActivity : Activity() {
    private lateinit var status: TextView
    private lateinit var mode: Spinner
    private lateinit var delay: Spinner
    private lateinit var preview: CheckBox
    private lateinit var stability: Spinner
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val pad=(24*resources.displayMetrics.density).toInt()
        val layout=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;setPadding(pad,pad*2,pad,pad) }
        fun text(s:String,size:Float)=TextView(this).apply {text=s;textSize=size;setPadding(0,8,0,16)}
        fun button(s:String, action:()->Unit)=Button(this).apply{text=s;setOnClickListener{action()}}
        layout.addView(text("EyeMouse",32f))
        layout.addView(text("Átila Haber — Desenvolvedor",14f))
        layout.addView(text("Controle do celular e computador • Protótipo 0.6.2",18f))
        layout.addView(button("Controlar computador (USB / Bluetooth)") {
            stopService(Intent(this,TrackingService::class.java))
            startActivity(Intent(this,DesktopActivity::class.java))
        })
        layout.addView(text("A câmera frontal estima seu olhar. Nenhuma imagem é armazenada pelo aplicativo. Mantenha o aparelho imóvel, em pé, e o rosto iluminado. Alinhe o rosto com a prévia. Após gravar a posição, olhe para os nove alvos de calibração e oito de verificação. A marca azul indica a referência; a verde ou laranja indica sua posição atual.",16f))
        status=text("",16f);layout.addView(status)
        layout.addView(button("1. Ativar acessibilidade") {startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))})
        layout.addView(text("Modo de controle",16f))
        mode=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("Mouse minimalista — somente cursor","Mouse minimalista — clique por fixação","Clique por fechamento voluntário dos olhos","Rolagem por olhar"))};layout.addView(mode)
        layout.addView(text("Tempo para clique por fixação",16f))
        delay=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("1 segundo","1,5 segundo","2 segundos"))};layout.addView(delay)
        layout.addView(text("Piscada: fixe o olhar, feche os dois olhos por meio segundo e reabra sem mudar o alvo. Rolagem: fixe o olhar no centro da borda superior ou inferior e volte ao centro para repetir. Modos experimentais.",14f))
        layout.addView(text("Estabilização do ponteiro (somente cursor)",16f))
        stability=Spinner(this).apply{adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,listOf("Estável — antitremor (padrão)","Equilibrado","Responsivo — movimentos pequenos"))}
        layout.addView(stability)
        layout.addView(text("Use Estável para reduzir oscilações; Responsivo para alvos próximos. Teste sem cliques.",14f))
        preview=CheckBox(this).apply{text="Manter prévia da câmera durante uso (somente cursor)"}
        layout.addView(preview)
        layout.addView(button("2. Iniciar / recalibrar") {begin()})
        layout.addView(button("Ver precisão da última calibração") {
            val report=getSharedPreferences("diagnostics",MODE_PRIVATE).getString("lastCalibration","Nenhuma calibração medida ainda.")
            android.app.AlertDialog.Builder(this).setTitle("Diagnóstico do olhar").setMessage(report+"\nRMS e pior erro são distâncias normalizadas na tela, medidas em oito alvos independentes. Não medem a precisão de cada clique. Gestos bloqueados se RMS > 6% ou pior erro > 10%.").setPositiveButton("OK",null).show()
        })
        layout.addView(button("Abrir área segura de testes") {startActivity(Intent(this,PracticeActivity::class.java))})
        layout.addView(button("Parar câmera e cursor") {stopService(Intent(this,TrackingService::class.java));status.text="Parado."})
        layout.addView(text("Comece com os cliques desligados para testar a precisão. Para interromper, use a notificação ou bloqueie a tela. A câmera pode ficar indisponível quando outro aplicativo a utiliza.",14f))
        setContentView(ScrollView(this).apply{addView(layout,ViewGroup.LayoutParams(-1,-2))})
    }
    override fun onResume(){super.onResume();status.text=if(EyeAccessibility.current!=null)"Acessibilidade conectada." else "Ative o serviço EyeMouse nas configurações."}
    private fun begin(){
        if(EyeAccessibility.current==null){status.text="Ative a acessibilidade primeiro.";return}
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED){requestPermissions(arrayOf(Manifest.permission.CAMERA),10);return}
        if(Build.VERSION.SDK_INT>=33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS),11);return}
        startTracking()
    }
    private fun startTracking(){
        try {ContextCompat.startForegroundService(this,Intent(this,TrackingService::class.java).putExtra("mode",ControlMode.values()[mode.selectedItemPosition.coerceIn(0,3)].name).putExtra("dwellMs",listOf(1000L,1500L,2000L)[delay.selectedItemPosition.coerceIn(0,2)]).putExtra("previewInCursor",preview.isChecked).putExtra("stability",StabilityProfile.values()[stability.selectedItemPosition.coerceIn(0,2)].name));status.text="Iniciando calibração. Olhe para os alvos."}
        catch(e:Exception){status.text="Falha ao iniciar: ${e.message}"}
    }
    override fun onRequestPermissionsResult(requestCode:Int,permissions:Array<out String>,grantResults:IntArray){
        super.onRequestPermissionsResult(requestCode,permissions,grantResults)
        if(grantResults.firstOrNull()==PackageManager.PERMISSION_GRANTED){if(requestCode==10)begin() else if(requestCode==11)startTracking()}
        else status.text="Permissão necessária para iniciar com segurança. Conceda-a e tente novamente."
    }
}
