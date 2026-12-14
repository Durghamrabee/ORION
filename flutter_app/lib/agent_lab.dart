import 'dart:convert';
import 'package:flutter/material.dart';
import 'core_client.dart';

class AgentLab extends StatefulWidget {
  const AgentLab({super.key,required this.client});
  final CoreClient client;
  @override
  State<AgentLab> createState()=>_AgentLabState();
}

class _AgentLabState extends State<AgentLab> {
  String mode='engineering';
  String formula='ohms-law';
  final input=TextEditingController();
  String output='Choose a role or deterministic tool. No model is loaded automatically.';
  bool busy=false;
  static const examples=<String,String>{
    'ohms-law':'{"voltage_v":12,"resistance_ohm":6}',
    'rc-lowpass':'{"resistance_ohm":1000,"capacitance_f":0.000001}',
    'buck-ideal':'{"input_v":24,"duty_ratio":0.5}',
    'lc-resonance':'{"inductance_h":0.001,"capacitance_f":0.000001}',
    'nyquist':'{"bandwidth_hz":1000}',
  };
  static const advanced=<String,String>{
    'engineering-symbolic':'{"coefficients":[1,-5,6]}',
    'engineering-control':'{"wn":10,"zeta":0.7}',
    'engineering-plc':'{"seconds":35,"green_s":10,"yellow_s":3,"all_red_s":2,"enabled":true}',
    'engineering-telemetry':r'{"line":"{\"protocol\":1,\"seq\":0,\"uptime_ms\":1000,\"adc_raw\":2048}"}',
  };
  static const engines=<String,String>{
    'plc-scan':r'{"program":{"inputs":["start","stop"],"blocks":[{"id":"motor","op":"SR","args":["start","stop"]}],"outputs":["motor"],"interlocks":[]},"scans":[{"start":true,"stop":false},{"start":false,"stop":false},{"start":false,"stop":true}],"scan_ms":100}',
    'linear-solve':r'{"matrix":[[2,1],[1,-1]],"rhs":[5,1]}',
    'signal-spectrum':r'{"samples":[0,1,0,-1,0,1,0,-1],"sample_hz":800}',
    'dc-network':r'{"nodes":["V","X","G"],"fixed_mv":{"V":12000,"G":0},"resistors":[{"a":"V","b":"X","ohm":1000},{"a":"X","b":"G","ohm":2000}]}',
    'control-transfer':r'{"numerator":[1],"denominator":[1,2,1],"duration_s":5,"samples":51}',
    'embedded-packet':r'{"schema":{"temperature":{"type":"float","min":-40,"max":125},"ready":{"type":"bool"}},"line":"{\"temperature\":23.5,\"ready\":true}"}',
    'logic-equivalence':r'{"left":{"inputs":["A","B"],"blocks":[{"id":"Y","op":"AND","args":["A","B"]}],"outputs":["Y"],"interlocks":[]},"right":{"inputs":["A","B"],"blocks":[{"id":"Y","op":"AND","args":["B","A"]}],"outputs":["Y"],"interlocks":[]}}',
  };
  @override
  void dispose(){input.dispose();super.dispose();}

  Future<void> submit()async{
    if(busy||input.text.trim().isEmpty)return;
    final text=input.text;
    final selected=mode;
    Map<String,dynamic> fields;
    String method;
    if(selected=='calculate'){
      try{
        final decoded=jsonDecode(text);
        if(decoded is! Map<String,dynamic>)throw const FormatException();
        fields={'formula':formula,'inputs':decoded};
      }catch(_){
        setState(()=>output='Enter the named numeric SI inputs as a JSON object.');return;
      }
      method='engineering-calculate';
    }else if(engines.containsKey(selected)){
      try{
        final decoded=jsonDecode(text);
        if(decoded is! Map<String,dynamic>)throw const FormatException();
        fields={'operation':selected,'inputs':decoded};
      }catch(_){
        setState(()=>output='Enter the required typed input object.');return;
      }
      method='engineering-engine';
    }else if(advanced.containsKey(selected)){
      try{
        final decoded=jsonDecode(text);
        if(decoded is! Map<String,dynamic>)throw const FormatException();
        fields=decoded;
      }catch(_){
        setState(()=>output='Enter a JSON object with the example fields.');return;
      }
      method=selected;
    }else if(selected=='syntax'){
      method='coding-check';fields={'source':text};
    }else{
      final consent=await showDialog<bool>(context:context,builder:(ctx)=>AlertDialog(
        title:const Text('Use local model?'),
        content:const Text('Send this prompt to the selected localhost Ollama model. No files, stored memory or tools are supplied. The answer is advisory and unverified.'),
        actions:[TextButton(onPressed:()=>Navigator.pop(ctx,false),child:const Text('Cancel')),
          FilledButton(onPressed:()=>Navigator.pop(ctx,true),child:const Text('Confirm'))]));
      if(!mounted||consent!=true)return;
      method='agent-ask';fields={'role':selected,'text':text,'confirmed':true};
    }
    setState((){busy=true;output='Processing...';});
    try{
      final r=await widget.client.call(method,fields);
      if(!mounted)return;
      setState(()=>output=(r['code']=='advisory'?'UNVERIFIED MODEL ANSWER\n\n':'')+
        (r['text']??r['code']).toString());
    }catch(_){
      if(mounted)setState(()=>output='Local core request failed.');
    }finally{if(mounted)setState(()=>busy=false);}
  }

  @override
  Widget build(BuildContext context)=>AlertDialog(
    title:const Text('ORION · Engineering & AI Lab'),
    content:SizedBox(width:640,child:SingleChildScrollView(child:Column(
      crossAxisAlignment:CrossAxisAlignment.stretch,mainAxisSize:MainAxisSize.min,children:[
        DropdownButtonFormField<String>(value:mode,isExpanded:true,
          decoration:const InputDecoration(labelText:'Specialist or tool'),
          items:const [
            DropdownMenuItem(value:'general',child:Text('General · Qwen3.5 4B')),
            DropdownMenuItem(value:'coding',child:Text('Coding · Qwen2.5-Coder 7B')),
            DropdownMenuItem(value:'engineering',child:Text('Engineering · DeepSeek R1 8B')),
            DropdownMenuItem(value:'calculate',child:Text('Engineering calculator · offline')),
            DropdownMenuItem(value:'syntax',child:Text('Python syntax check · offline')),
            DropdownMenuItem(value:'engineering-symbolic',child:Text('SymPy · exact polynomial roots')),
            DropdownMenuItem(value:'engineering-control',child:Text('Control · second-order step response')),
            DropdownMenuItem(value:'engineering-plc',child:Text('Example · traffic simulation')),
            DropdownMenuItem(value:'plc-scan',child:Text('PLC · general block interpreter')),
            DropdownMenuItem(value:'linear-solve',child:Text('Numerical · linear systems')),
            DropdownMenuItem(value:'signal-spectrum',child:Text('Signals · general spectrum')),
            DropdownMenuItem(value:'dc-network',child:Text('Circuits · DC nodal analysis')),
            DropdownMenuItem(value:'control-transfer',child:Text('Control · general transfer function')),
            DropdownMenuItem(value:'embedded-packet',child:Text('Embedded · typed telemetry')),
            DropdownMenuItem(value:'logic-equivalence',child:Text('Formal · Boolean equivalence')),
            DropdownMenuItem(value:'engineering-telemetry',child:Text('ESP32 · parse telemetry')),
          ],
          onChanged:busy?null:(value){if(value!=null)setState((){mode=value;input.text=mode=='calculate'?examples[formula]!:(engines[mode]??advanced[mode]??'');});}),
        if(mode=='calculate')...[
          const SizedBox(height:12),
          DropdownButtonFormField<String>(value:formula,
            decoration:const InputDecoration(labelText:'Formula'),
            items:[for(final key in examples.keys)DropdownMenuItem(value:key,child:Text(key))],
            onChanged:busy?null:(value){if(value!=null)setState((){formula=value;input.text=examples[value]!;});}),
        ],
        const SizedBox(height:12),
        TextField(controller:input,enabled:!busy,minLines:3,maxLines:6,
          maxLength:mode=='syntax'?12000:engines.containsKey(mode)?16000:4096,
          decoration:InputDecoration(labelText:mode=='calculate'||advanced.containsKey(mode)||engines.containsKey(mode)?'Input values (JSON)':mode=='syntax'?'Python source':'Prompt')),
        FilledButton(onPressed:busy?null:submit,child:Text(busy?'Processing…':'Run')),
        const Divider(),
        SelectableText(output),
      ]))),
    actions:[TextButton(onPressed:busy?null:()=>Navigator.pop(context),child:const Text('Close'))]);
}
