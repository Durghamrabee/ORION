import 'dart:convert';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'core_client.dart';

const bg=Color(0xff071019), panel=Color(0xff101e2b), cyan=Color(0xff67e8f9), muted=Color(0xff9aafbf);

void main(List<String> args)=>runApp(OrionApp(client:LocalCoreClient(enableFull:args.contains('--full'))));

class OrionApp extends StatelessWidget {
  const OrionApp({super.key,required this.client});
  final CoreClient client;
  @override
  Widget build(BuildContext context)=>MaterialApp(
    title:'ORION / Ω',debugShowCheckedModeBanner:false,
    theme:ThemeData.dark(useMaterial3:true).copyWith(
      scaffoldBackgroundColor:bg,
      colorScheme:const ColorScheme.dark(primary:cyan,surface:panel),
      inputDecorationTheme:const InputDecorationTheme(border:OutlineInputBorder())),
    home:CommandCenter(client:client));
}

class CommandCenter extends StatefulWidget {
  const CommandCenter({super.key,required this.client});
  final CoreClient client;
  @override
  State<CommandCenter> createState()=>_CommandCenterState();
}

class _CommandCenterState extends State<CommandCenter>{
  final input=TextEditingController(), scroll=ScrollController();
  final messages=<(String,String)>[
    ('ORION','Ready. Try: show tasks | add task Review ORION | daily briefing')];
  Map<String,dynamic>? pending;
  String? pendingId,lastResponse,localModel;
  String pendingRisk='ASK';
  String lastRoute='rules';
  bool busy=false;
  String state='LOCAL INTERFACE';
  Map<String,String> metrics={};
  CoreClient get client=>widget.client;
  @override
  void dispose(){input.dispose();scroll.dispose();super.dispose();}

  void append(String who,String text){
    if(!mounted)return;
    setState((){
      messages.add((who,text.length>32768?text.substring(0,32768):text));
      if(messages.length>80)messages.removeAt(0);
    });
    WidgetsBinding.instance.addPostFrameCallback((_){
      if(mounted&&scroll.hasClients)scroll.jumpTo(scroll.position.maxScrollExtent);
    });
  }

  Future<void> run(Future<void> Function() work)async{
    if(busy||!client.connected)return;
    setState((){busy=true;state='PROCESSING';});
    try{await work();}
    catch(_){append('ORION','Local core unavailable or response interrupted. If approval was sent, retry the same pending plan.');}
    finally{
      if(mounted)setState((){busy=false;state=pending==null?'READY':'AWAITING APPROVAL';});
    }
  }

  void showResult(Map<String,dynamic> r){
    final text=(r['text']??r['code']).toString();
    lastResponse=text;
    append('ORION · '+r['code'].toString(),text);
  }

  Future<void> send([String? shortcut])async{
    if(busy||!client.connected)return;
    if(pending!=null){append('ORION','Approve or cancel the pending plan first.');return;}
    final text=(shortcut??input.text).trim();
    if(text.isEmpty||text.length>2048)return;
    input.clear();append('YOU',text);
    await run(()async{
      final r=await client.call('prepare',{'text':text,if(localModel!=null)'local_model':localModel});
      if(!mounted)return;
      setState(()=>lastRoute=(r['route']??'rules').toString());
      if(r['ok']!=true||r['plan'] is! Map<String,dynamic>){showResult(r);return;}
      final plan=r['plan'] as Map<String,dynamic>;
      final risk=r['risk'];
      final level=risk is Map ? risk['level'].toString().toUpperCase() :
        (plan['requires_approval']==true?'ASK':'UNKNOWN');
      append('SUPERVISOR','Route: '+lastRoute+' · Risk: '+level);
      if(plan['requires_approval']==true){
        setState((){pending=plan;pendingId=requestId();pendingRisk=level;});
        append('PLAN · REVIEW',planDescription(plan));
      }else{showResult(await client.call('execute',{'plan':plan}));}
    });
  }

  Future<bool> confirm(String title,String text)async=>
    await showDialog<bool>(context:context,builder:(context)=>AlertDialog(
      title:Text(title),content:SingleChildScrollView(child:SelectableText(text)),
      actions:[
        TextButton(onPressed:()=>Navigator.pop(context,false),child:const Text('Cancel')),
        FilledButton(onPressed:()=>Navigator.pop(context,true),child:const Text('Confirm')),
      ]))??false;

  Future<void> approve()async{
    final plan=pending;
    if(plan==null||busy)return;
    if(!await confirm('Approve exact plan','Risk: '+pendingRisk+'\n\n'+planDescription(plan))||!mounted)return;
    await run(()async{
      final r=await client.call('execute',{'plan':plan,'approval':plan['fingerprint'],'request_id':pendingId});
      if(!mounted)return;
      if(r['code']!='storage_error')setState((){pending=null;pendingId=null;});
      showResult(r);
    });
  }

  Future<void> simulate()async{
    final plan=pending;if(plan==null)return;
    await run(()async=>showResult(await client.call('simulate',{'plan':plan})));
  }

  Future<void> refreshMetrics()async=>run(()async{
    final r=await client.call('system-metrics');
    if(!mounted)return;
    if(r['ok']==true){
      final parsed=<String,String>{};
      for(final line in r['text'].toString().split('\n')){
        final i=line.indexOf('=');
        if(i>0)parsed[line.substring(0,i)]=line.substring(i+1);
      }
      setState(()=>metrics=parsed);
    }else{setState(()=>metrics={});showResult(r);}
  });

  Future<void> modelSettings() async {
    if(disabled||pending!=null)return;
    var candidate=localModel??'';
    final chosen=await showDialog<String>(context:context,builder:(context)=>AlertDialog(
      title:const Text('Intelligence settings'),
      content:SingleChildScrollView(child:Column(mainAxisSize:MainAxisSize.min,
        crossAxisAlignment:CrossAxisAlignment.start,children:[
          const Text('Rules run first. Optional Ollama handles unmatched requests through localhost only. Install Ollama and download a model separately. The request text is sent to that local service; no database context is added.'),
          const SizedBox(height:16),
          TextFormField(initialValue:candidate,maxLength:128,
            decoration:const InputDecoration(labelText:'Ollama model (e.g. qwen2.5:3b)'),
            onChanged:(value)=>candidate=value),
        ])),
      actions:[
        TextButton(onPressed:()=>Navigator.pop(context),child:const Text('Cancel')),
        TextButton(onPressed:()=>Navigator.pop(context,''),child:const Text('Rules only')),
        FilledButton(onPressed:()=>Navigator.pop(context,candidate.trim()),child:const Text('Use local model')),
      ]));
    if(!mounted||chosen==null)return;
    if(chosen.isNotEmpty&&!RegExp(r'^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}
    final r=await client.call('readiness');
    if(r['ok']==true){
      final checks=(r['readiness'] as Map)['checks'] as Map;
      append('READINESS',checks.entries.map((e)=>e.key.toString()+': '+(e.value==true?'available':'not configured')).join('\n')
        +'\nNative devices require manual verification.');
    }else{showResult(r);}
  });

  Future<void> localAction(String method,String label,[Map<String,dynamic> fields=const {}])async{
    if(!client.full||busy)return;
    if(!await confirm(label,'Perform this action once on this computer?')||!mounted)return;
    await run(()async{
      final r=await client.call(method,{'confirmed':true,...fields});
      if(!mounted)return;
      if(r['ok']!=true){showResult(r);return;}
      if(method=='voice-listen'){
        input.text=r['text'].toString();append('VOICE','Review recognized text before sending.');
      }else if(method=='screen-preview'){
        final bytes=base64Decode(r['image'] as String);
        await showDialog<void>(context:context,builder:(context)=>AlertDialog(
          title:const Text('Local screen preview'),
          content:SizedBox(width:850,child:SingleChildScrollView(child:Column(
            mainAxisSize:MainAxisSize.min,children:[Image.memory(bytes),SelectableText(r['text'].toString())]))),
          actions:[TextButton(onPressed:()=>Navigator.pop(context),child:const Text('Close'))]));
      }else{showResult(r);}
    });
  }

  Widget card(Widget child)=>Container(
    padding:const EdgeInsets.all(14),
    decoration:BoxDecoration(color:panel,borderRadius:BorderRadius.circular(12),border:Border.all(color:const Color(0xff244051))),
    child:child);
  Widget action(IconData icon,String label,VoidCallback? callback)=>OutlinedButton.icon(
    onPressed:callback,icon:Icon(icon,size:18),label:Text(label));
  bool get disabled=>busy||!client.connected;

  Widget sidebar()=>card(SingleChildScrollView(child:Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
    const SizedBox(height:170,child:OrionOrb()),
    const Center(child:Text('ORION / FLUTTER RC',style:TextStyle(color:cyan))),
    const SizedBox(height:20),
    action(Icons.speed,'System Metrics',disabled?null:refreshMetrics),
    action(Icons.task_alt,'Tasks',disabled?null:()=>send('show tasks')),
    action(Icons.calendar_today,'Daily Briefing',disabled?null:()=>send('daily briefing')),
    action(Icons.search,'Memory Search',disabled?null:(){input.text='search for ';input.selection=TextSelection.collapsed(offset:input.text.length);}),
    action(Icons.verified_user_outlined,'Readiness Check',disabled?null:readiness),
    action(Icons.psychology_outlined,'Intelligence',disabled||pending!=null?null:modelSettings),
    action(Icons.security,'Security',disabled?null:securityCatalog),
    const Divider(),
    action(Icons.description_outlined,'Notepad',disabled||!client.full?null:()=>localAction('desktop-launch','Open Notepad',{'name':'notepad'})),
    action(Icons.calculate_outlined,'Calculator',disabled||!client.full?null:()=>localAction('desktop-launch','Open Calculator',{'name':'calculator'})),
    const SizedBox(height:12),
    const Text('LOCAL FIRST\nNo remote connection',style:TextStyle(color:muted,fontSize:12)),
  ])));

  Widget meter(String label,String key){
    final value=double.tryParse(metrics[key]??'');
    return Padding(padding:const EdgeInsets.symmetric(vertical:10),child:Column(
      crossAxisAlignment:CrossAxisAlignment.start,children:[
        Row(mainAxisAlignment:MainAxisAlignment.spaceBetween,children:[
          Text(label),Text(value==null?'—':value.toStringAsFixed(1)+'%')]),
        const SizedBox(height:8),
        LinearProgressIndicator(value:value==null?0:(value/100).clamp(0,1).toDouble(),backgroundColor:bg,color:cyan),
      ]));
  }
  Widget statusPanel()=>card(SingleChildScrollView(child:Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
    const Text('SYSTEM METRICS',style:TextStyle(color:cyan,fontWeight:FontWeight.bold)),
    meter('CPU','cpu_percent'),meter('RAM','ram_percent'),const Divider(),
    Text('LOCAL STATUS\n'+(client.connected?'Transport available':'Disconnected')),
    const SizedBox(height:12),
    Text('Mode: '+(localModel==null?'rules / offline':'rules + local Ollama')+'\nLast route: '+lastRoute+'\nInteraction: '+(client.full?'opt-in enabled':'disabled'),style:const TextStyle(color:muted)),
    const SizedBox(height:12),
    const Text('Metrics are measured on request. No simulated values.',style:TextStyle(color:muted)),
  ])));

  Widget center()=>card(Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
    const Text('COMMAND CENTER / ENGLISH',style:TextStyle(color:cyan,fontSize:17,fontWeight:FontWeight.w700)),
    const SizedBox(height:12),
    Expanded(child:ListView.builder(controller:scroll,itemCount:messages.length,itemBuilder:(context,i){
      final (who,text)=messages[i];
      return Padding(padding:const EdgeInsets.only(bottom:10),child:Container(
        decoration:BoxDecoration(color:bg,borderRadius:BorderRadius.circular(8),
          border:Border.all(color:who=='YOU'?muted.withAlpha(80):cyan.withAlpha(75))),
        padding:const EdgeInsets.all(12),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
          Text(who,style:const TextStyle(color:cyan,fontWeight:FontWeight.bold)),
          const SizedBox(height:6),SelectableText(text),
        ])));
    })),
    TextField(controller:input,enabled:!disabled,maxLength:2048,onSubmitted:(_)=>send(),
      decoration:const InputDecoration(hintText:'Enter your request...',counterText:'')),
    const SizedBox(height:10),
    Wrap(spacing:8,runSpacing:6,children:[
      FilledButton.icon(onPressed:disabled?null:()=>send(),icon:const Icon(Icons.send),label:const Text('Send')),
      action(Icons.mic,'Mic · 5s',disabled||!client.full?null:()=>localAction('voice-listen','Record locally for five seconds')),
      action(Icons.volume_up,'Speak',disabled||!client.full||lastResponse==null?null:
        ()=>localAction('voice-speak','Speak response',{'text':lastResponse!.substring(0,math.min(lastResponse!.length,1500))})),
      action(Icons.monitor,'Screen',disabled||!client.full?null:()=>localAction('screen-preview','Capture screen')),
      action(Icons.text_snippet_outlined,'Screen OCR',disabled||!client.full?null:
        ()=>localAction('screen-preview','Capture and extract text locally',{'ocr':'eng+ara'})),
      action(Icons.clear,'Clear',busy||pending!=null?null:()=>setState((){messages.clear();lastResponse=null;})),
    ]),
    const Divider(),
    Wrap(spacing:8,runSpacing:6,children:[
      FilledButton(onPressed:busy||pending==null?null:approve,child:const Text('Approve Exact Plan')),
      action(Icons.science_outlined,'Simulate',busy||pending==null?null:simulate),
      action(Icons.cancel_outlined,'Cancel Plan',busy||pending==null?null:(){
        setState((){pending=null;pendingId=null;state='READY';});
        append('ORION','Pending plan discarded. Previously submitted operations are not undone.');
      }),
    ]),
  ]));

  @override
  Widget build(BuildContext context)=>LayoutBuilder(builder:(context,constraints){
    final wide=constraints.maxWidth>=1100, medium=constraints.maxWidth>=760;
    return Scaffold(
      appBar:AppBar(backgroundColor:bg,title:const Text('Ω  ORION',style:TextStyle(color:cyan,fontWeight:FontWeight.bold)),
        actions:[
          if(busy)const Padding(padding:EdgeInsets.all(14),child:SizedBox.square(dimension:18,child:CircularProgressIndicator(strokeWidth:2))),
          Padding(padding:const EdgeInsets.all(12),child:Center(child:Text(state,style:const TextStyle(color:cyan,fontSize:11)))),
          if(!wide)Builder(builder:(context)=>IconButton(onPressed:()=>Scaffold.of(context).openEndDrawer(),icon:const Icon(Icons.speed))),
        ]),
      drawer:medium?null:Drawer(backgroundColor:bg,child:SafeArea(child:sidebar())),
      endDrawer:wide?null:Drawer(backgroundColor:bg,child:SafeArea(child:statusPanel())),
      body:Padding(padding:const EdgeInsets.all(10),child:Row(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
        if(medium)...[SizedBox(width:220,child:sidebar()),const SizedBox(width:10)],
        Expanded(child:center()),
        if(wide)...[const SizedBox(width:10),SizedBox(width:230,child:statusPanel())],
      ])));
  });
}

class OrionOrb extends StatefulWidget{
  const OrionOrb({super.key});
  @override
  State<OrionOrb> createState()=>_OrionOrbState();
}
class _OrionOrbState extends State<OrionOrb> with SingleTickerProviderStateMixin{
  late final AnimationController controller=AnimationController(vsync:this,duration:const Duration(seconds:24))..repeat();
  @override
  void dispose(){controller.dispose();super.dispose();}
  @override
  Widget build(BuildContext context)=>CustomPaint(painter:OrbPainter(controller),
    child:const Center(child:Text('Ω',style:TextStyle(color:cyan,fontSize:48))));
}
class OrbPainter extends CustomPainter{
  OrbPainter(this.animation):super(repaint:animation);
  final Animation<double> animation;
  @override
  void paint(Canvas canvas,Size size){
    final center=size.center(Offset.zero),radius=math.min(size.width,size.height)/2-8;
    final paint=Paint()..style=PaintingStyle.stroke..color=cyan.withAlpha(130)..strokeWidth=1;
    for(final fraction in [0.44,0.63,0.82,1.0]){canvas.drawCircle(center,radius*fraction,paint);}
    paint.color=cyan;paint.strokeWidth=3;
    final angle=animation.value*math.pi*2;
    canvas.drawArc(Rect.fromCircle(center:center,radius:radius),angle,1.5,false,paint);
    canvas.drawArc(Rect.fromCircle(center:center,radius:radius*.82),-angle,1.0,false,paint);
  }
  @override
  bool shouldRepaint(covariant OrbPainter oldDelegate)=>oldDelegate.animation!=animation;
}
).hasMatch(chosen)){
      append('INTELLIGENCE','Invalid model name. Settings unchanged.');return;
    }
    setState(()=>localModel=chosen.isEmpty?null:chosen);
    append('INTELLIGENCE',localModel==null?'Rules-only mode.':'Local model selected: '+localModel!+' (availability not yet verified).');
  }

  Future<void> securityCatalog() async=>run(()async{
    final r=await client.call('risk-catalog');
    if(!mounted)return;
    if(r['ok']!=true){showResult(r);return;}
    final tools=r['tools'] as List;
    await showDialog<void>(context:context,builder:(context)=>AlertDialog(
      title:const Text('Security · Cognitive tools'),
      content:SizedBox(width:480,child:SingleChildScrollView(child:Column(
        crossAxisAlignment:CrossAxisAlignment.start,mainAxisSize:MainAxisSize.min,children:[
          const Text('SAFE: read only. MONITOR: personal-data reads (normal audit). ASK: exact approval required. BLOCK: unavailable or denied. This catalog is not an OS sandbox.'),
          const SizedBox(height:12),
          for(final tool in tools) Padding(padding:const EdgeInsets.symmetric(vertical:4),
            child:Row(children:[Expanded(child:Text(tool['tool'].toString())),
              Text(tool['risk'].toString().toUpperCase(),style:const TextStyle(color:cyan))])),
        ]))),
      actions:[TextButton(onPressed:()=>Navigator.pop(context),child:const Text('Close'))]));
  });

  Future<void> readiness()async=>run(()async{
    final r=await client.call('readiness');
    if(r['ok']==true){
      final checks=(r['readiness'] as Map)['checks'] as Map;
      append('READINESS',checks.entries.map((e)=>e.key.toString()+': '+(e.value==true?'available':'not configured')).join('\n')
        +'\nNative devices require manual verification.');
    }else{showResult(r);}
  });

  Future<void> localAction(String method,String label,[Map<String,dynamic> fields=const {}])async{
    if(!client.full||busy)return;
    if(!await confirm(label,'Perform this action once on this computer?')||!mounted)return;
    await run(()async{
      final r=await client.call(method,{'confirmed':true,...fields});
      if(!mounted)return;
      if(r['ok']!=true){showResult(r);return;}
      if(method=='voice-listen'){
        input.text=r['text'].toString();append('VOICE','Review recognized text before sending.');
      }else if(method=='screen-preview'){
        final bytes=base64Decode(r['image'] as String);
        await showDialog<void>(context:context,builder:(context)=>AlertDialog(
          title:const Text('Local screen preview'),
          content:SizedBox(width:850,child:SingleChildScrollView(child:Column(
            mainAxisSize:MainAxisSize.min,children:[Image.memory(bytes),SelectableText(r['text'].toString())]))),
          actions:[TextButton(onPressed:()=>Navigator.pop(context),child:const Text('Close'))]));
      }else{showResult(r);}
    });
  }

  Widget card(Widget child)=>Container(
    padding:const EdgeInsets.all(14),
    decoration:BoxDecoration(color:panel,borderRadius:BorderRadius.circular(12),border:Border.all(color:const Color(0xff244051))),
    child:child);
  Widget action(IconData icon,String label,VoidCallback? callback)=>OutlinedButton.icon(
    onPressed:callback,icon:Icon(icon,size:18),label:Text(label));
  bool get disabled=>busy||!client.connected;

  Widget sidebar()=>card(SingleChildScrollView(child:Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
    const SizedBox(height:170,child:OrionOrb()),
    const Center(child:Text('ORION / FLUTTER RC',style:TextStyle(color:cyan))),
    const SizedBox(height:20),
    action(Icons.speed,'System Metrics',disabled?null:refreshMetrics),
    action(Icons.task_alt,'Tasks',disabled?null:()=>send('show tasks')),
    action(Icons.calendar_today,'Daily Briefing',disabled?null:()=>send('daily briefing')),
    action(Icons.search,'Memory Search',disabled?null:(){input.text='search for ';input.selection=TextSelection.collapsed(offset:input.text.length);}),
    action(Icons.verified_user_outlined,'Readiness Check',disabled?null:readiness),
    const Divider(),
    action(Icons.description_outlined,'Notepad',disabled||!client.full?null:()=>localAction('desktop-launch','Open Notepad',{'name':'notepad'})),
    action(Icons.calculate_outlined,'Calculator',disabled||!client.full?null:()=>localAction('desktop-launch','Open Calculator',{'name':'calculator'})),
    const SizedBox(height:12),
    const Text('LOCAL FIRST\nNo remote connection',style:TextStyle(color:muted,fontSize:12)),
  ])));

  Widget meter(String label,String key){
    final value=double.tryParse(metrics[key]??'');
    return Padding(padding:const EdgeInsets.symmetric(vertical:10),child:Column(
      crossAxisAlignment:CrossAxisAlignment.start,children:[
        Row(mainAxisAlignment:MainAxisAlignment.spaceBetween,children:[
          Text(label),Text(value==null?'—':value.toStringAsFixed(1)+'%')]),
        const SizedBox(height:8),
        LinearProgressIndicator(value:value==null?0:(value/100).clamp(0,1).toDouble(),backgroundColor:bg,color:cyan),
      ]));
  }
  Widget statusPanel()=>card(SingleChildScrollView(child:Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
    const Text('SYSTEM METRICS',style:TextStyle(color:cyan,fontWeight:FontWeight.bold)),
    meter('CPU','cpu_percent'),meter('RAM','ram_percent'),const Divider(),
    Text('LOCAL STATUS\n'+(client.connected?'Transport available':'Disconnected')),
    const SizedBox(height:12),
    Text('Mode: rules / offline\nInteraction: '+(client.full?'opt-in enabled':'disabled'),style:const TextStyle(color:muted)),
    const SizedBox(height:12),
    const Text('Metrics are measured on request. No simulated values.',style:TextStyle(color:muted)),
  ])));

  Widget center()=>card(Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
    const Text('COMMAND CENTER / ENGLISH',style:TextStyle(color:cyan,fontSize:17,fontWeight:FontWeight.w700)),
    const SizedBox(height:12),
    Expanded(child:ListView.builder(controller:scroll,itemCount:messages.length,itemBuilder:(context,i){
      final (who,text)=messages[i];
      return Padding(padding:const EdgeInsets.only(bottom:10),child:Container(
        decoration:BoxDecoration(color:bg,borderRadius:BorderRadius.circular(8),
          border:Border.all(color:who=='YOU'?muted.withAlpha(80):cyan.withAlpha(75))),
        padding:const EdgeInsets.all(12),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
          Text(who,style:const TextStyle(color:cyan,fontWeight:FontWeight.bold)),
          const SizedBox(height:6),SelectableText(text),
        ])));
    })),
    TextField(controller:input,enabled:!disabled,maxLength:2048,onSubmitted:(_)=>send(),
      decoration:const InputDecoration(hintText:'Enter your request...',counterText:'')),
    const SizedBox(height:10),
    Wrap(spacing:8,runSpacing:6,children:[
      FilledButton.icon(onPressed:disabled?null:()=>send(),icon:const Icon(Icons.send),label:const Text('Send')),
      action(Icons.mic,'Mic · 5s',disabled||!client.full?null:()=>localAction('voice-listen','Record locally for five seconds')),
      action(Icons.volume_up,'Speak',disabled||!client.full||lastResponse==null?null:
        ()=>localAction('voice-speak','Speak response',{'text':lastResponse!.substring(0,math.min(lastResponse!.length,1500))})),
      action(Icons.monitor,'Screen',disabled||!client.full?null:()=>localAction('screen-preview','Capture screen')),
      action(Icons.text_snippet_outlined,'Screen OCR',disabled||!client.full?null:
        ()=>localAction('screen-preview','Capture and extract text locally',{'ocr':'eng+ara'})),
      action(Icons.clear,'Clear',busy||pending!=null?null:()=>setState((){messages.clear();lastResponse=null;})),
    ]),
    const Divider(),
    Wrap(spacing:8,runSpacing:6,children:[
      FilledButton(onPressed:busy||pending==null?null:approve,child:const Text('Approve Exact Plan')),
      action(Icons.science_outlined,'Simulate',busy||pending==null?null:simulate),
      action(Icons.cancel_outlined,'Cancel Plan',busy||pending==null?null:(){
        setState((){pending=null;pendingId=null;state='READY';});
        append('ORION','Pending plan discarded. Previously submitted operations are not undone.');
      }),
    ]),
  ]));

  @override
  Widget build(BuildContext context)=>LayoutBuilder(builder:(context,constraints){
    final wide=constraints.maxWidth>=1100, medium=constraints.maxWidth>=760;
    return Scaffold(
      appBar:AppBar(backgroundColor:bg,title:const Text('Ω  ORION',style:TextStyle(color:cyan,fontWeight:FontWeight.bold)),
        actions:[
          if(busy)const Padding(padding:EdgeInsets.all(14),child:SizedBox.square(dimension:18,child:CircularProgressIndicator(strokeWidth:2))),
          Padding(padding:const EdgeInsets.all(12),child:Center(child:Text(state,style:const TextStyle(color:cyan,fontSize:11)))),
          if(!wide)Builder(builder:(context)=>IconButton(onPressed:()=>Scaffold.of(context).openEndDrawer(),icon:const Icon(Icons.speed))),
        ]),
      drawer:medium?null:Drawer(backgroundColor:bg,child:SafeArea(child:sidebar())),
      endDrawer:wide?null:Drawer(backgroundColor:bg,child:SafeArea(child:statusPanel())),
      body:Padding(padding:const EdgeInsets.all(10),child:Row(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
        if(medium)...[SizedBox(width:220,child:sidebar()),const SizedBox(width:10)],
        Expanded(child:center()),
        if(wide)...[const SizedBox(width:10),SizedBox(width:230,child:statusPanel())],
      ])));
  });
}

class OrionOrb extends StatefulWidget{
  const OrionOrb({super.key});
  @override
  State<OrionOrb> createState()=>_OrionOrbState();
}
class _OrionOrbState extends State<OrionOrb> with SingleTickerProviderStateMixin{
  late final AnimationController controller=AnimationController(vsync:this,duration:const Duration(seconds:24))..repeat();
  @override
  void dispose(){controller.dispose();super.dispose();}
  @override
  Widget build(BuildContext context)=>CustomPaint(painter:OrbPainter(controller),
    child:const Center(child:Text('Ω',style:TextStyle(color:cyan,fontSize:48))));
}
class OrbPainter extends CustomPainter{
  OrbPainter(this.animation):super(repaint:animation);
  final Animation<double> animation;
  @override
  void paint(Canvas canvas,Size size){
    final center=size.center(Offset.zero),radius=math.min(size.width,size.height)/2-8;
    final paint=Paint()..style=PaintingStyle.stroke..color=cyan.withAlpha(130)..strokeWidth=1;
    for(final fraction in [0.44,0.63,0.82,1.0]){canvas.drawCircle(center,radius*fraction,paint);}
    paint.color=cyan;paint.strokeWidth=3;
    final angle=animation.value*math.pi*2;
    canvas.drawArc(Rect.fromCircle(center:center,radius:radius),angle,1.5,false,paint);
    canvas.drawArc(Rect.fromCircle(center:center,radius:radius*.82),-angle,1.0,false,paint);
  }
  @override
  bool shouldRepaint(covariant OrbPainter oldDelegate)=>oldDelegate.animation!=animation;
}
