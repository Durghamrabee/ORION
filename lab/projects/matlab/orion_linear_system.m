function result = orion_linear_system(A,b)
% General square linear system. Invoke explicitly in licensed MATLAB.
arguments
    A double {mustBeFinite,mustBeReal}
    b double {mustBeFinite,mustBeReal}
end
[n,m] = size(A);
assert(n==m && n>=1 && n<=64 && isequal(size(b),[n,1]),'Invalid dimensions');
assert(rcond(A)>1e-12,'Singular or ill-conditioned matrix');
x=A\b;
result=struct('solution',x,'residual_inf',norm(A*x-b,inf));
end
