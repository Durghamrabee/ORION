"""Strict input contracts for all general-purpose engines."""
import math
import re

NAME=re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}\Z")


def fields(value,keys):
    if type(value) is not dict or set(value)!=set(keys):
        raise ValueError("Invalid or missing input fields")
    return value


def name(value):
    if not isinstance(value,str) or not NAME.fullmatch(value):
        raise ValueError("Invalid identifier")
    return value


def integer(value,lo,hi):
    if type(value) is not int or not lo<=value<=hi:
        raise ValueError("Integer outside permitted range")
    return value


def number(value,lo=-1e9,hi=1e9):
    if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
        raise ValueError("Numeric input outside permitted range")
    return float(value)


def sequence(value,lo,hi):
    if type(value) is not list or not lo<=len(value)<=hi:
        raise ValueError("Invalid sequence length")
    return value


def boolean(value):
    if type(value) is not bool:
        raise ValueError("Expected a Boolean")
    return value
