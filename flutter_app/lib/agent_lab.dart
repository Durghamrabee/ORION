import 'dart:convert';
import 'package:flutter/material.dart';
import 'core_client.dart';
import 'response_plot.dart';
import 'labels.dart';

class AgentLab extends StatefulWidget {
  const AgentLab({super.key,required this.client});
  final CoreClient client;
  @override
  State<AgentLab> createState()=>_AgentLabState();
}

class _AgentLabState extends State<AgentLab> {
  String tr(String label)=>translate(context,label);
  String mode='engineering';
  Map<String,dynamic>? plot;
  bool pdf=false;
  static const analyses={'pid-design':'pid','pid':'pid','telemetry':'telemetry','divider':'divider','simulink':'simulink'};
  static const exportable={'calculate':'calculate','engineering-control':'control','engineering-plc':'plc',...analyses};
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
    'pid-design':'{"gain":1,"tau":2,"target":0.8,"kd":0.2}',
    'pid':'{"gain":1,"tau":2,"kp":2,"ki":1,"kd":0.1}',
    'divider':'{"vin":12,"r1":1000,"r2":2000}',
    'simulink':'{}',
    'telemetry':r'{"lines":"{\"protocol\":1,\"seq\":1,\"uptime_ms\":100,\"adc_raw\":512}\n{\"protocol\":1,\"seq\":2,\"uptime_ms\":200,\"adc_raw\":805}"}',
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
        title:Text(tr('Use local model?')),
        content:Text(tr('Send this prompt to the selected localhost Ollama model. No files, stored memory or tools are supplied. The answer is advisory and unverified.')),
        actions:[TextButton(onPressed:()=>Navigator.pop(ctx,false),child:Text(tr('Cancel'))),
          FilledButton(onPressed:()=>Navigator.pop(ctx,true),child:Text(tr('Confirm')))]));
      if(!mounted||consent!=true)return;
      method='agent-ask';fields={'role':selected,'text':text,'confirmed':true};
    }
    if(analyses.containsKey(selected)||pdf&&exportable.containsKey(selected)){
      final consent=await showDialog<bool>(context:context,builder:(ctx)=>AlertDialog(
        title:Text(tr('Confirm analysis')),
        content:SingleChildScrollView(child:SelectableText(selected+'\n'+text+
          (pdf?tr('\nSave a new PDF in reports beside the database.'):'')+
          (selected=='simulink'||selected=='divider'?tr('\nRun the fixed external simulator locally.') : ''))),
        actions:[
          TextButton(onPressed:()=>Navigator.pop(ctx,false),child:Text(tr('Cancel'))),
          FilledButton(onPressed:()=>Navigator.pop(ctx,true),child:Text(tr('Confirm'))),
        ]));
      if(!mounted||consent!=true)return;
      fields={'tool':exportable[selected],'inputs':fields,'pdf':pdf,'confirmed':true};
      method='engineering-analysis';
    }
    setState((){busy=true;plot=null;output='Processing...';});
    try{
      final r=await widget.client.call(method,fields);
      if(!mounted)return;
      final data=r['analysis'];
      if(data is Map<String,dynamic>&&data['response'] is List&&data['time_s'] is List)plot=data;
      setState(()=>output=(r['code']=='advisory'?'UNVERIFIED MODEL ANSWER\n\n':'')+
        (r['text']??r['code']).toString());
    }catch(_){
      if(mounted)setState(()=>output='Local core request failed.');
    }finally{if(mounted)setState(()=>busy=false);}
  }

  @override
  Widget build(BuildContext context)=>AlertDialog(
    title:Text(tr('ORION · Engineering & AI Lab')),
    content:SizedBox(width:640,child:SingleChildScrollView(child:Column(
      crossAxisAlignment:CrossAxisAlignment.stretch,mainAxisSize:MainAxisSize.min,children:[
        DropdownButtonFormField<String>(value:mode,
          decoration:InputDecoration(labelText:tr('Specialist or tool')),
          isExpanded:true,
          items:[
            DropdownMenuItem(value:'general',child:Text(tr('General · Qwen3.5 4B'))),
            DropdownMenuItem(value:'coding',child:Text(tr('Coding · Qwen2.5-Coder 7B'))),
            DropdownMenuItem(value:'engineering',child:Text(tr('Engineering · DeepSeek R1 8B'))),
            DropdownMenuItem(value:'calculate',child:Text(tr('Engineering calculator · offline'))),
            DropdownMenuItem(value:'syntax',child:Text(tr('Python syntax check · offline'))),
            DropdownMenuItem(value:'engineering-symbolic',child:Text(tr('SymPy · exact polynomial roots'))),
            DropdownMenuItem(value:'engineering-control',child:Text(tr('Control · second-order step response'))),
            DropdownMenuItem(value:'engineering-plc',child:Text(tr('PLC · traffic simulation'))),
            DropdownMenuItem(value:'pid-design',child:Text(tr('PID · design'))),
            DropdownMenuItem(value:'pid',child:Text(tr('PID · step response'))),
            DropdownMenuItem(value:'divider',child:Text(tr('ngspice · DC divider'))),
            DropdownMenuItem(value:'simulink',child:Text(tr('MATLAB / Simulink · RC'))),
            DropdownMenuItem(value:'telemetry',child:Text(tr('ESP32 · sample series'))),
            DropdownMenuItem(value:'engineering-telemetry',child:Text(tr('ESP32 · parse telemetry'))),
          ],
          onChanged:busy?null:(value){if(value!=null)setState((){mode=value;plot=null;pdf=false;output='';input.text=mode=='calculate'?examples[formula]!:(advanced[mode]??'');});}),
        if(mode=='calculate')...[
          const SizedBox(height:12),
          DropdownButtonFormField<String>(value:formula,
            decoration:InputDecoration(labelText:tr('Formula')),
            items:[for(final key in examples.keys)DropdownMenuItem(value:key,child:Text(key))],
            onChanged:busy?null:(value){if(value!=null)setState((){formula=value;output='';input.text=examples[value]!;});}),
        ],
        const SizedBox(height:12),
        TextField(controller:input,enabled:!busy,minLines:3,maxLines:6,
          maxLength:mode=='syntax'?12000:4096,
          decoration:InputDecoration(labelText:tr(mode=='calculate'||advanced.containsKey(mode)?'Input values (JSON)':mode=='syntax'?'Python source':'Prompt'))),
        if(exportable.containsKey(mode))CheckboxListTile(value:pdf,onChanged:busy?null:(v)=>setState(()=>pdf=v!),title:Text(tr('Export PDF'))),
        if(plot!=null)ResponsePlot(data:plot!,key:ObjectKey(plot)),
        FilledButton(onPressed:busy?null:submit,child:Text(tr(busy?'Processing…':'Run'))),
        const Divider(),
        SelectableText(tr(output)),
      ]))),
    actions:[TextButton(onPressed:busy?null:()=>Navigator.pop(context),child:Text(tr('Close')))]);
}
