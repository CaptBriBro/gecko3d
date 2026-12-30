"""Bounded arithmetic formulas. Never evaluate arbitrary Python source."""
import ast, math, operator
from typing import Annotated
from pydantic import Field

Formulas=Annotated[dict[str,Annotated[str,Field(min_length=1,max_length=200)]],Field(max_length=100)]

class FormulaEngine:
    binary={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
    unary={ast.UAdd:operator.pos,ast.USub:operator.neg}
    @classmethod
    def resolve(cls, values, formulas, overrides=None):
        overrides=overrides or {}
        if set(overrides)-set(values):raise ValueError('Parametro sconosciuto: '+str(set(overrides)-set(values)))
        if set(formulas)-set(values):raise ValueError('La formula deve avere come destinazione un parametro esposto')
        if set(overrides)&set(formulas):raise ValueError('Parametro derivato: modifica le quote di origine')
        result={**values,**overrides};active=set();done=set();trees={}
        for name,source in formulas.items():
            try:tree=ast.parse(source,mode='eval')
            except SyntaxError as e:raise ValueError('Formula non valida: '+name) from e
            if len(list(ast.walk(tree)))>80:raise ValueError('Formula troppo complessa')
            trees[name]=tree.body
        def numeric(x):
            if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or abs(x)>1e9:raise ValueError('Risultato formula non numerico o fuori limite')
            return x
        def name_value(name):
            if name not in result:raise ValueError('Parametro sconosciuto nella formula: '+name)
            if name in active:raise ValueError('Dipendenza circolare nelle formule: '+name)
            if name not in trees or name in done:return numeric(result[name])
            active.add(name)
            try:result[name]=numeric(evaluate(trees[name]));done.add(name);return result[name]
            finally:active.remove(name)
        def evaluate(node):
            if isinstance(node,ast.Constant):return numeric(node.value)
            if isinstance(node,ast.Name):return name_value(node.id)
            if isinstance(node,ast.BinOp) and type(node.op) in cls.binary:
                try:return numeric(cls.binary[type(node.op)](evaluate(node.left),evaluate(node.right)))
                except ZeroDivisionError as e:raise ValueError('Divisione per zero nella formula') from e
            if isinstance(node,ast.UnaryOp) and type(node.op) in cls.unary:return numeric(cls.unary[type(node.op)](evaluate(node.operand)))
            raise ValueError('Formula non consentita: solo numeri, parametri, + - * / e parentesi')
        for name in formulas:name_value(name)
        return result
