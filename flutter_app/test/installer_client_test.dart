import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:orion_desktop/core_client.dart';

void main(){
  test('bundled runtime takes precedence over inherited environment',()async{
    final root=await Directory.systemTemp.createTemp('orion-runtime-');
    try{
      final runtime=Directory(root.path+Platform.pathSeparator+'runtime');
      await runtime.create();
      final python=File(runtime.path+Platform.pathSeparator+'python.exe');
      await python.create();
      final result=LocalCoreClient.resolvePython(
        executable:root.path+Platform.pathSeparator+'orion_desktop.exe',
        environment:{'ORION_PYTHON':'fallback.exe'});
      expect(result,Platform.isWindows?python.path:'fallback.exe');
      expect(LocalCoreClient(python:'explicit.exe').python,'explicit.exe');
    }finally{await root.delete(recursive:true);}
  });
  test('full mode explicitly enabled on desktop',(){
    final core=LocalCoreClient(enableFull:true);
    expect(core.full,core.connected);
  });
}
