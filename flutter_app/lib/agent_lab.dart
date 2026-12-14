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
        DropdownButtonFormField<String>(value:mode,
          decoration:const InputDecoration(labelText:'Specialist or tool'),
          items:const [
            DropdownMenuItem(value:'general',child:Text('General · Qwen3.5 4B')),
            DropdownMenuItem(value:'coding',child:Text('Coding · Qwen2.5-Coder 7B')),
            DropdownMenuItem(value:'engineering',child:Text('Engineering · DeepSeek R1 8B')),
            DropdownMenuItem(value:'calculate',child:Text('Engineering calculator · offline')),
            DropdownMenuItem(value:'syntax',child:Text('Python syntax check · offline')),
            DropdownMenuItem(value:'engineering-symbolic',child:Text('SymPy · exact polynomial roots')),
            DropdownMenuItem(value:'engineering-control',child:Text('Control · second-order step response')),
            DropdownMenuItem(value:'engineering-plc',child:Text('PLC · traffic simulation')),
            DropdownMenuItem(value:'engineering-telemetry',child:Text('ESP32 · parse telemetry')),
          ],
          onChanged:busy?null:(value){if(value!=null)setState((){mode=value;input.text=mode=='calculate'?examples[formula]!:(advanced[mode]??'');});}),
        if(mode=='calculate')...[
          const SizedBox(height:12),
          DropdownButtonFormField<String>(value:formula,
            decoration:const InputDecoration(labelText:'Formula'),
            items:[for(final key in examples.keys)DropdownMenuItem(value:key,child:Text(key))],
            onChanged:busy?null:(value){if(value!=null)setState((){formula=value;input.text=examples[value]!;});}),
        ],
        const SizedBox(height:12),
        TextField(controller:input,enabled:!busy,minLines:3,maxLines:6,
          maxLength:mode=='syntax'?12000:4096,
          decoration:InputDecoration(labelText:mode=='calculate'||advanced.containsKey(mode)?'Input values (JSON)':mode=='syntax'?'Python source':'Prompt')),
        FilledButton(onPressed:busy?null:submit,child:Text(busy?'Processing…':'Run')),
        const Divider(),
        SelectableText(output),
      ]))),
    actions:[TextButton(onPressed:busy?null:()=>Navigator.pop(context),child:const Text('Close'))]);
}
