import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:orion_desktop/main.dart';
import 'package:orion_desktop/core_client.dart';

class FakeCore implements CoreClient{
  final calls=<String>[];
  final plan=<String,dynamic>{'intent':'task-add','steps':[{'tool':'task-add','args':['Review']}],
    'requires_approval':true,'fingerprint':'test-fingerprint'};
  @override
  bool get connected=>true;
  @override
  bool get full=>false;
  @override
  Future<Map<String,dynamic>> call(String method,[Map<String,dynamic> fields=const {}])async{
    calls.add(method);
    if(method=='prepare')return {'ok':true,'code':'planned','plan':plan,'route':'rules','risk':{'level':'ask'}};
    if(method=='risk-catalog')return {'ok':true,'code':'ok','tools':[{'tool':'task-add','risk':'ask'}]};
    if(method=='simulate')return {'ok':true,'code':'simulated','text':'Rolled back'};
    if(method=='mission-stage'){
      expect(fields['plan'],plan);expect(fields['confirmed'],true);
      return {'ok':true,'code':'ok','text':'Job #1 pending approval.','critic':{'state':'passed','code':'simulated'}};
    }
    if(method=='execute'){
      expect(fields['plan'],plan);
      expect(fields['approval'],'test-fingerprint');
      expect((fields['request_id'] as String).length,48);
      return {'ok':true,'code':'ok','text':'Committed'};
    }
    return {'ok':false,'code':'invalid'};
  }
}
void main(){
  testWidgets('exact plan approval and simulation',(tester)async{
    tester.view.physicalSize=const Size(1400,900);
    tester.view.devicePixelRatio=1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final fake=FakeCore();
    await tester.pumpWidget(OrionApp(client:fake));
    await tester.enterText(find.byType(TextField),'add task Review');
    await tester.tap(find.text('Send'));
    await tester.pump();await tester.pump(const Duration(milliseconds:200));
    expect(fake.calls,['prepare']);
    expect(find.text('Route: rules · Risk: ASK'),findsOneWidget);
    await tester.tap(find.text('Simulate'));
    await tester.pump();await tester.pump(const Duration(milliseconds:200));
    expect(fake.calls,['prepare','simulate']);
    await tester.tap(find.text('Approve Exact Plan'));
    await tester.pump();await tester.pump(const Duration(milliseconds:300));
    await tester.tap(find.text('Confirm'));
    await tester.pump();await tester.pump(const Duration(milliseconds:300));
    expect(fake.calls,['prepare','simulate','execute']);
    expect(find.text('Committed'),findsOneWidget);
    expect(tester.takeException(),isNull);
  });
  testWidgets('stage mission does not execute or approve',(tester)async{
    tester.view.physicalSize=const Size(1400,900);
    tester.view.devicePixelRatio=1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final fake=FakeCore();
    await tester.pumpWidget(OrionApp(client:fake));
    await tester.enterText(find.byType(TextField),'add task Review');
    await tester.tap(find.text('Send'));
    await tester.pump();await tester.pump(const Duration(milliseconds:200));
    await tester.tap(find.text('Stage Mission'));
    await tester.pump();await tester.pump(const Duration(milliseconds:300));
    await tester.tap(find.text('Confirm'));
    await tester.pump();await tester.pump(const Duration(milliseconds:300));
    expect(fake.calls,['prepare','mission-stage']);
    expect(find.text('Job #1 pending approval.'),findsOneWidget);
    expect(tester.takeException(),isNull);
  });
  testWidgets('narrow layout',(tester)async{
    tester.view.physicalSize=const Size(390,800);
    tester.view.devicePixelRatio=1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(OrionApp(client:FakeCore()));
    await tester.pump();
    expect(find.text('COMMAND CENTER / ENGLISH'),findsOneWidget);
    expect(tester.takeException(),isNull);
  });
}
