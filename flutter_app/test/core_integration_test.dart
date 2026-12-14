import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:orion_desktop/core_client.dart';

void main(){
  test('real Python subprocess round-trip and idempotency',()async{
    final temp=await Directory.systemTemp.createTemp('orion-flutter-');
    try{
      final core=LocalCoreClient(database:temp.path+Platform.pathSeparator+'test.sqlite3');
      final result=await core.call('prepare',{'text':'add task Flutter'});
      expect(result['ok'],true);
      final plan=result['plan'] as Map<String,dynamic>;
      expect((await core.call('simulate',{'plan':plan}))['code'],'simulated');
      final fields={'plan':plan,'approval':plan['fingerprint'],'request_id':requestId()};
      expect((await core.call('execute',fields))['ok'],true);
      expect((await core.call('execute',fields))['code'],'replayed');
    }finally{await temp.delete(recursive:true);}
  },skip:Platform.environment['ORION_INTEGRATION']!='1');
}
