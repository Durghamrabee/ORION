import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:orion_desktop/agent_lab.dart';
import 'package:orion_desktop/core_client.dart';

class LabCore implements CoreClient {
  final calls=<String>[];
  @override
  bool get connected=>true;
  @override
  bool get full=>false;
  @override
  Future<Map<String,dynamic>> call(String method,[Map<String,dynamic> fields=const {}])async{
    calls.add(method);
    expect(fields['role'],'engineering');
    expect(fields['confirmed'],true);
    return {'ok':true,'code':'advisory','text':'RC draft'};
  }
}
void main(){
  testWidgets('agent prompt requires local consent',(tester)async{
    tester.view.physicalSize=const Size(1000,800);
    tester.view.devicePixelRatio=1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final client=LabCore();
    await tester.pumpWidget(MaterialApp(home:Scaffold(body:AgentLab(client:client))));
    await tester.enterText(find.byType(TextField),'Analyze RC');
    await tester.tap(find.text('Run'));
    await tester.pumpAndSettle();
    expect(client.calls,isEmpty);
    await tester.tap(find.text('Confirm'));
    await tester.pumpAndSettle();
    expect(client.calls,['agent-ask']);
    expect(find.text('UNVERIFIED MODEL ANSWER\n\nRC draft'),findsOneWidget);
    expect(tester.takeException(),isNull);
  });
}
