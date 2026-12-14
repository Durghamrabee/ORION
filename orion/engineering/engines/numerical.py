"""Project-independent exact linear algebra and bounded signal analysis."""
from fractions import Fraction
import cmath
import math
from .common import integer,number,sequence


def solve_exact(matrix,rhs):
    """Gaussian elimination on rational values; reject singular matrices."""
    n=len(matrix)
    a=[[Fraction(x) for x in row]+[Fraction(y)] for row,y in zip(matrix,rhs)]
    for col in range(n):
        pivot=next((i for i in range(col,n) if a[i][col]),None)
        if pivot is None:
            raise ValueError("Singular system; no unique solution")
        a[col],a[pivot]=a[pivot],a[col]
        scale=a[col][col]
        a[col]=[x/scale for x in a[col]]
        for i in range(n):
            if i!=col:
                scale=a[i][col]
                a[i]=[x-scale*y for x,y in zip(a[i],a[col])]
    return [row[-1] for row in a]


def linear(matrix,rhs):
    n=len(sequence(matrix,1,16))
    a=[[integer(x,-1000000,1000000) for x in sequence(row,n,n)] for row in matrix]
    b=[integer(x,-1000000,1000000) for x in sequence(rhs,n,n)]
    x=solve_exact(a,b)
    return {"method":"exact_rational_elimination","solution":[str(v) for v in x],
            "residual_zero":all(sum(c*v for c,v in zip(row,x))==y for row,y in zip(a,b))}


def spectrum(samples,sample_hz):
    values=[number(x) for x in sequence(samples,2,256)]
    fs=number(sample_hz,1e-6,1e9)
    n=len(values)
    bins=[]
    for k in range(n//2+1):
        z=sum(v*cmath.exp(-2j*math.pi*k*i/n) for i,v in enumerate(values))/n
        scale=1 if k==0 or (n%2==0 and k==n//2) else 2
        bins.append({"hz":k*fs/n,"amplitude":abs(z)*scale})
    return {"method":"direct_dft","bins":bins,
            "assumptions":"Uniform real-valued samples, rectangular window, one-sided amplitude spectrum."}
