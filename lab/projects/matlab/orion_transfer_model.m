function result = orion_transfer_model(num,den,stopTime)
% General proper SISO continuous transfer model in a temporary Simulink system.
% No generated/user code evaluation and no persistent model or hardware I/O.
arguments
    num (1,:) double {mustBeFinite,mustBeReal}
    den (1,:) double {mustBeFinite,mustBeReal}
    stopTime (1,1) double {mustBeFinite,mustBePositive}
end
assert(~isempty(num) && num(1)~=0 && numel(den)>=2 && den(1)~=0 ...
    && numel(num)<=numel(den) && numel(den)<=5 && stopTime<=1000,'Invalid model');
[~,suffix]=fileparts(tempname);
mdl=['orion_lti_' suffix];
new_system(mdl);
cleanup=onCleanup(@() close_system(mdl,0)); %#ok<NASGU>
add_block('simulink/Sources/Step',[mdl '/Step'],'Time','0','Before','0','After','1');
add_block('simulink/Continuous/Transfer Fcn',[mdl '/Plant'], ...
    'Numerator',mat2str(num),'Denominator',mat2str(den));
add_block('simulink/Sinks/To Workspace',[mdl '/Log'], ...
    'VariableName','wave','SaveFormat','Timeseries');
add_line(mdl,'Step/1','Plant/1');
add_line(mdl,'Plant/1','Log/1');
set_param(mdl,'StopTime',num2str(stopTime),'MaxStep',num2str(stopTime/200), ...
    'ReturnWorkspaceOutputs','on');
out=sim(mdl);
wave=out.get('wave');
result=struct('time_s',wave.Time,'response',wave.Data,'poles',roots(den));
end
