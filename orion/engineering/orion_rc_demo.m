function result = orion_rc_demo()
% Fixed ideal RC model; creates a temporary unsaved Simulink diagram.
% Requires MATLAB + Simulink. No device communication or persistent files.
R = 1000;
C = 1e-6;
tau = R*C;
[~, suffix] = fileparts(tempname);
mdl = ['orion_rc_' suffix];
new_system(mdl);
cleanup = onCleanup(@() close_system(mdl,0)); %#ok<NASGU>
add_block('simulink/Sources/Step',[mdl '/Step'],'Time','0','Before','0','After','1');
add_block('simulink/Continuous/Transfer Fcn',[mdl '/RC'], ...
    'Numerator','1','Denominator',mat2str([tau 1]));
add_block('simulink/Sinks/To Workspace',[mdl '/Log'], ...
    'VariableName','vout','SaveFormat','Timeseries');
add_line(mdl,'Step/1','RC/1');
add_line(mdl,'RC/1','Log/1');
set_param(mdl,'StopTime',num2str(5*tau),'MaxStep',num2str(tau/100), ...
    'RelTol','1e-7','AbsTol','1e-9','ReturnWorkspaceOutputs','on');
out = sim(mdl);
wave = out.get('vout');
actual = double(wave.Data(end));
expected = 1-exp(-5);
assert(abs(actual-expected)<1e-4,'ORION:RCMismatch','RC simulation differs from reference');
result = struct('method','simulink_rc','actual_v',actual,'expected_v',expected,'verified',true);
disp(jsonencode(result));
end
