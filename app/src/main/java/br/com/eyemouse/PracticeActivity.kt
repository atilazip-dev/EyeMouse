package br.com.eyemouse

import android.app.Activity
import android.os.Bundle
import android.widget.*

/** Harmless target screen for manual verification of actual injected touches. */
class PracticeActivity:Activity(){
    override fun onCreate(savedInstanceState:Bundle?){
        super.onCreate(savedInstanceState)
        var taps=0
        val d=resources.displayMetrics.density
        val root=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL;setPadding((12*d).toInt(),(12*d).toInt(),(12*d).toInt(),(12*d).toInt())}
        val title=TextView(this).apply{text="Área de testes — nenhum comando externo";textSize=20f}
        val count=TextView(this).apply{text="Toques registrados: 0";textSize=18f}
        root.addView(title);root.addView(count)
        for(row in 0..2){
            val line=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL}
            for(col in 0..2){
                val name="${row*3+col+1}"
                val b=Button(this).apply{text=name;setOnClickListener{taps++;count.text="Toques: $taps • último alvo: $name"}}
                line.addView(b,LinearLayout.LayoutParams(0,-1,1f))
            }
            root.addView(line,LinearLayout.LayoutParams(-1,0,1f))
        }
        root.addView(Button(this).apply{text="Zerar contador";setOnClickListener{taps=0;count.text="Toques registrados: 0"}})
        setContentView(root)
    }
}
