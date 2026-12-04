#!/usr/bin/env python3
"""General-purpose LOLCODE 1.4-to-C99 compiler (`lolc.py`)."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


MULTI_KEYWORDS = [
    "IF U SAY SO",
    "IM OUTTA YR",
    "HOW IZ I",
    "IM IN YR",
    "QUOSHUNT OF",
    "PRODUKT OF",
    "SMALLR OF",
    "BIGGR OF",
    "BOTH SAEM",
    "EITHER OF",
    "I HAS A",
    "ITZ A",
    "O RLY?",
    "YA RLY",
    "NO WAI",
    "CAN HAS",
    "FOUND YR",
    "BOTH OF",
    "WON OF",
    "ALL OF",
    "ANY OF",
    "SUM OF",
    "DIFF OF",
    "MOD OF",
    "HAS A",
    "I IZ",
]

SINGLE_KEYWORDS = {
    "HAI",
    "KTHXBYE",
    "VISIBLE",
    "MEBBE",
    "OIC",
    "GTFO",
    "SMOOSH",
    "MAEK",
    "MKAY",
    "UPPIN",
    "NERFIN",
    "TIL",
    "WILE",
    "SRS",
    "ITZ",
    "YR",
    "AN",
    "NOT",
    "DIFFRINT",
    "A",
    "R",
    "NOOB",
    "TROOF",
    "NUMBR",
    "NUMBAR",
    "YARN",
    "BUKKIT",
    "WIN",
    "FAIL",
    "IT",
    "!",
}

BINARY_OPS = {
    "SUM OF": "lol_add",
    "DIFF OF": "lol_sub",
    "PRODUKT OF": "lol_mul",
    "QUOSHUNT OF": "lol_div",
    "MOD OF": "lol_mod",
    "BIGGR OF": "lol_max",
    "SMALLR OF": "lol_min",
    "BOTH SAEM": "lol_eq",
    "DIFFRINT": "lol_neq",
    "BOTH OF": "lol_and",
    "EITHER OF": "lol_or",
    "WON OF": "lol_xor",
}


@dataclass
class Token:
    kind: str  # KW, IDENT, INT, FLOAT, STR, OP, NL
    value: Any
    line: int


def _decode_yarn(raw: str) -> bytes:
    """Decode a LOLCODE YARN string body into UTF-8/raw bytes."""
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == ":" and i + 1 < n:
            nxt = raw[i + 1]
            if nxt == ")":
                out.append(0x0A)
                i += 2
                continue
            if nxt == ">":
                out.append(0x09)
                i += 2
                continue
            if nxt == "o":
                out.append(0x07)
                i += 2
                continue
            if nxt == '"':
                out.append(0x22)
                i += 2
                continue
            if nxt == ":":
                out.append(0x3A)
                i += 2
                continue
            if nxt == "(":
                close = raw.find(")", i + 2)
                if close != -1:
                    hex_str = raw[i + 2 : close]
                    if re.fullmatch(r"[0-9A-Fa-f]+", hex_str):
                        out.append(int(hex_str, 16) & 0xFF)
                        i = close + 1
                        continue
        out.extend(ch.encode("utf-8"))
        i += 1
    return bytes(out)


def _strip_comments_and_join(source: str) -> list[tuple[int, str]]:
    """Split source into logical lines handling BTW, OBTW..TLDR, commas, and '...'."""
    source = source.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    raw_lines = source.split("\n")

    logical_lines: list[tuple[int, str]] = []
    in_obtw = False
    buf = ""
    buf_line = 1

    for lineno, line in enumerate(raw_lines, start=1):
        # Scan outside strings for BTW and OBTW/TLDR and line breaks (,)
        stripped_parts: list[str] = []
        i = 0
        n = len(line)
        while i < n:
            if in_obtw:
                m = re.search(r"\bTLDR\b", line[i:])
                if m:
                    i += m.end()
                    in_obtw = False
                else:
                    i = n
                continue

            ch = line[i]
            if ch == '"':
                # Consume string literal keeping escape :"
                j = i + 1
                while j < n:
                    if line[j] == ":" and j + 1 < n:
                        j += 2
                    elif line[j] == '"':
                        j += 1
                        break
                    else:
                        j += 1
                stripped_parts.append(line[i:j])
                i = j
                continue

            if ch == ",":
                stripped_parts.append(" , ")
                i += 1
                continue

            # Word check for BTW / OBTW
            if (i == 0 or line[i - 1].isspace() or line[i - 1] == ","):
                if re.match(r"BTW(?:\s|$)", line[i:]):
                    break
                if re.match(r"OBTW(?:\s|$)", line[i:]):
                    in_obtw = True
                    i += 4
                    continue

            stripped_parts.append(ch)
            i += 1

        cleaned = "".join(stripped_parts).strip()
        if not cleaned:
            if buf:
                logical_lines.append((buf_line, buf.strip()))
                buf = ""
            continue

        if cleaned.endswith("..."):
            if not buf:
                buf_line = lineno
            buf += " " + cleaned[:-3].rstrip()
        else:
            if buf:
                combined = (buf + " " + cleaned).strip()
                buf = ""
                first_ln = buf_line
            else:
                combined = cleaned
                first_ln = lineno

            # Split unquoted commas cleanly into separate logical statements
            cur: list[str] = []
            k = 0
            m_len = len(combined)
            while k < m_len:
                c = combined[k]
                if c == '"':
                    j = k + 1
                    while j < m_len:
                        if combined[j] == ":" and j + 1 < m_len:
                            j += 2
                        elif combined[j] == '"':
                            j += 1
                            break
                        else:
                            j += 1
                    cur.append(combined[k:j])
                    k = j
                elif c == ",":
                    seg = "".join(cur).strip()
                    if seg:
                        logical_lines.append((first_ln, seg))
                    cur = []
                    k += 1
                else:
                    cur.append(c)
                    k += 1
            tail = "".join(cur).strip()
            if tail:
                logical_lines.append((first_ln, tail))

    if buf.strip():
        logical_lines.append((buf_line, buf.strip()))
    return logical_lines


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    for lineno, line in _strip_comments_and_join(source):
        i = 0
        n = len(line)
        line_start_idx = len(tokens)
        while i < n:
            if line[i].isspace():
                i += 1
                continue

            if line[i] == '"':
                j = i + 1
                while j < n:
                    if line[j] == ":" and j + 1 < n:
                        j += 2
                    elif line[j] == '"':
                        j += 1
                        break
                    else:
                        j += 1
                tokens.append(Token("STR", _decode_yarn(line[i + 1 : j - 1]), lineno))
                i = j
                continue

            if line[i] == "!":
                tokens.append(Token("KW", "!", lineno))
                i += 1
                continue

            if line[i : i + 2] == "'Z" and (i + 2 == n or line[i + 2].isspace()):
                tokens.append(Token("OP", "'Z", lineno))
                i += 2
                continue

            # Try greedy multi-word keyword match
            matched_kw = None
            for kw in MULTI_KEYWORDS:
                klen = len(kw)
                if line.startswith(kw, i):
                    end = i + klen
                    if end == n or line[end].isspace() or line[end] == ",":
                        matched_kw = kw
                        break
            if matched_kw:
                tokens.append(Token("KW", matched_kw, lineno))
                i += len(matched_kw)
                continue

            # Single word / number / identifier (stopping before "'Z" or whitespace or "!")
            m = re.match(r"[^\s!]+?(?='Z(?:\s|$)|[\s!]|$)", line[i:])
            if not m:
                raise SyntaxError(f"Line {lineno}: unexpected character {line[i]!r}")
            word = m.group(0)
            i += len(word)

            if word in SINGLE_KEYWORDS:
                tokens.append(Token("KW", word, lineno))
            elif re.fullmatch(r"-?\d+", word):
                tokens.append(Token("INT", int(word), lineno))
            elif re.fullmatch(r"-?\d+\.\d+", word):
                tokens.append(Token("FLOAT", float(word), lineno))
            else:
                tokens.append(Token("IDENT", word, lineno))

        if len(tokens) > line_start_idx:
            tokens.append(Token("NL", "\n", lineno))
    return tokens


def _c_str_literal(b: bytes) -> str:
    parts = ['"']
    for byte in b:
        if byte == 0x22:
            parts.append('\\"')
        elif byte == 0x5C:
            parts.append("\\\\")
        elif byte == 0x0A:
            parts.append("\\n")
        elif byte == 0x0D:
            parts.append("\\r")
        elif byte == 0x09:
            parts.append("\\t")
        elif 32 <= byte <= 126:
            parts.append(chr(byte))
        else:
            # Avoid hex escape greediness by closing and reopening string literal if needed
            parts.append(f'\\x{byte:02x}" "')
    parts.append('"')
    return "".join(parts)


class Compiler:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.globals: list[str] = []
        self.global_set: set[str] = set()
        self.functions: list[tuple[str, list[str], str]] = []
        self.label_counter = 0

    def peek(self, offset: int = 0) -> Token | None:
        idx = self.pos + offset
        return self.tokens[idx] if 0 <= idx < len(self.tokens) else None

    def next(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def at_nl(self) -> bool:
        t = self.peek()
        return t is None or t.kind == "NL"

    def eat_nl(self) -> None:
        while self.peek() and self.peek().kind == "NL":
            self.next()

    def expect_kw(self, kw: str) -> None:
        t = self.next()
        if t.kind != "KW" or t.value != kw:
            raise SyntaxError(f"Line {t.line}: expected {kw!r}, got {t}")

    def accept_kw(self, kw: str) -> bool:
        t = self.peek()
        if t and t.kind == "KW" and t.value == kw:
            self.next()
            return True
        return False

    def _var_c(self, name: str, locals_set: set[str]) -> str:
        if name == "IT":
            return "v_IT"
        if name in locals_set:
            return f"l_{name}"
        if name in self.global_set:
            return f"g_{name}"
        # Implicit reference in locals if inside function
        return f"l_{name}"

    def _declare_var(self, name: str, locals_set: set[str] | None) -> str:
        if locals_set is None:
            if name not in self.global_set:
                self.global_set.add(name)
                self.globals.append(name)
            return f"g_{name}"
        locals_set.add(name)
        return f"l_{name}"

    def parse_expr(self, locals_set: set[str]) -> str:
        t = self.peek()
        if t is None or t.kind == "NL":
            raise SyntaxError("Unexpected end of line in expression")

        if t.kind == "INT":
            self.next()
            return f"lol_int({t.value}LL)"
        if t.kind == "FLOAT":
            self.next()
            return f"lol_float({t.value})"
        if t.kind == "STR":
            self.next()
            b: bytes = t.value
            return f"lol_str({_c_str_literal(b)}, {len(b)})"
        if t.kind == "KW":
            if t.value == "WIN":
                self.next()
                return "lol_bool(1)"
            if t.value == "FAIL":
                self.next()
                return "lol_bool(0)"
            if t.value == "NOOB":
                self.next()
                return "lol_noob()"
            if t.value == "IT":
                self.next()
                return "v_IT"
            if t.value in BINARY_OPS:
                fn = BINARY_OPS[self.next().value]
                lhs = self.parse_expr(locals_set)
                self.accept_kw("AN")
                rhs = self.parse_expr(locals_set)
                return f"{fn}({lhs}, {rhs})"
            if t.value == "NOT":
                self.next()
                e = self.parse_expr(locals_set)
                return f"lol_bool(!lol_truthy({e}))"
            if t.value == "MAEK":
                self.next()
                e = self.parse_expr(locals_set)
                self.accept_kw("A")
                typ = self.next()
                if typ.kind != "KW":
                    raise SyntaxError(f"Line {typ.line}: invalid MAEK target {typ}")
                if typ.value == "NUMBR":
                    return f"lol_to_numbr({e})"
                if typ.value == "NUMBAR":
                    return f"lol_to_numbar({e})"
                if typ.value == "YARN":
                    return f"lol_to_yarn({e})"
                if typ.value == "TROOF":
                    return f"lol_bool(lol_truthy({e}))"
                raise SyntaxError(f"Line {typ.line}: unsupported MAEK target {typ.value}")
            if t.value == "SMOOSH":
                self.next()
                args: list[str] = []
                while not self.at_nl():
                    if self.accept_kw("MKAY"):
                        break
                    self.accept_kw("AN")
                    if self.at_nl() or self.accept_kw("MKAY"):
                        break
                    args.append(self.parse_expr(locals_set))
                if not args:
                    return 'lol_str("", 0)'
                res = args[0]
                for a in args[1:]:
                    res = f"lol_smoosh2({res}, {a})"
                return res
            if t.value in ("ALL OF", "ANY OF"):
                is_all = t.value == "ALL OF"
                self.next()
                args = []
                while not self.at_nl():
                    if self.accept_kw("MKAY"):
                        break
                    self.accept_kw("AN")
                    if self.at_nl() or self.accept_kw("MKAY"):
                        break
                    args.append(f"lol_truthy({self.parse_expr(locals_set)})")
                op = " && " if is_all else " || "
                default = "1" if is_all else "0"
                return f"lol_bool({op.join(args) if args else default})"
            if t.value == "I IZ":
                self.next()
                return self.parse_call(locals_set)

        if t.kind == "IDENT":
            ident = self.next().value
            cvar = self._var_c(ident, locals_set)
            if self.peek() and self.peek().kind == "OP" and self.peek().value == "'Z":
                self.next()
                if self.accept_kw("SRS"):
                    key_e = self.parse_expr(locals_set)
                    return f"lol_bukkit_get({cvar}, {key_e})"
                slot = self.next()
                slot_bytes = slot.value.encode("utf-8")
                return f"lol_bukkit_get({cvar}, lol_str({_c_str_literal(slot_bytes)}, {len(slot_bytes)}))"
            return cvar

        raise SyntaxError(f"Line {t.line}: unexpected token in expression: {t}")

    def parse_call(self, locals_set: set[str]) -> str:
        target = self.next()
        if target.kind != "IDENT":
            raise SyntaxError(f"Line {target.line}: expected function name, got {target}")
        if self.peek() and self.peek().kind == "OP" and self.peek().value == "'Z":
            self.next()
            meth = self.next()
            if target.value == "STDIO":
                args: list[str] = []
                while not self.at_nl():
                    if self.accept_kw("MKAY"):
                        break
                    self.accept_kw("AN")
                    self.accept_kw("YR")
                    if self.at_nl() or self.accept_kw("MKAY"):
                        break
                    args.append(self.parse_expr(locals_set))
                if meth.value == "OPEN":
                    return f"lol_stdio_open({args[0]}, {args[1]})"
                if meth.value == "LUK":
                    return f"lol_stdio_luk({args[0]}, {args[1]})"
                if meth.value == "CLOSE":
                    return f"lol_stdio_close({args[0]})"
            raise SyntaxError(f"Line {target.line}: unsupported method {target.value}'Z {meth.value}")

        args = []
        while not self.at_nl():
            if self.accept_kw("MKAY"):
                break
            self.accept_kw("AN")
            self.accept_kw("YR")
            if self.at_nl() or self.accept_kw("MKAY"):
                break
            args.append(self.parse_expr(locals_set))
        return f"fn_{target.value}({', '.join(args)})"

    def parse_block(
        self,
        stop_kws: set[str],
        locals_set: set[str] | None,
        fn_local_decls: list[str] | None,
        in_function: bool,
    ) -> str:
        lines: list[str] = []
        effective_locals = locals_set if locals_set is not None else set()

        while True:
            self.eat_nl()
            t = self.peek()
            if t is None:
                break
            if t.kind == "KW" and t.value in stop_kws:
                break

            if t.kind == "KW" and t.value == "HAI":
                self.next()
                if not self.at_nl():
                    self.next()  # version number
                continue

            if t.kind == "KW" and t.value == "CAN HAS":
                self.next()
                while not self.at_nl():
                    self.next()
                continue

            if t.kind == "KW" and t.value == "HOW IZ I":
                self.next()
                fname_tok = self.next()
                fname = fname_tok.value
                params: list[str] = []
                while not self.at_nl():
                    self.accept_kw("AN")
                    self.accept_kw("YR")
                    if self.at_nl():
                        break
                    params.append(self.next().value)
                self.eat_nl()
                fn_locals = set(params)
                fn_decls: list[str] = []
                body = self.parse_block({"IF U SAY SO"}, fn_locals, fn_decls, True)
                self.expect_kw("IF U SAY SO")
                self.functions.append((fname, params, "\n".join(fn_decls) + ("\n" if fn_decls else "") + body))
                continue

            if t.kind == "KW" and t.value == "I HAS A":
                self.next()
                vname = self.next().value
                cvar = self._declare_var(vname, locals_set)
                if locals_set is not None and fn_local_decls is not None:
                    decl = f"  LolVal {cvar} = lol_noob();"
                    if decl not in fn_local_decls:
                        fn_local_decls.append(decl)
                if self.accept_kw("ITZ A"):
                    typ = self.next().value
                    if typ == "BUKKIT":
                        lines.append(f"  {cvar} = lol_bukkit_new();")
                    elif typ == "NOOB":
                        lines.append(f"  {cvar} = lol_noob();")
                    else:
                        lines.append(f"  {cvar} = lol_noob();")
                elif self.accept_kw("ITZ"):
                    expr_c = self.parse_expr(effective_locals)
                    lines.append(f"  {cvar} = {expr_c};")
                continue

            if t.kind == "KW" and t.value == "VISIBLE":
                self.next()
                exprs: list[str] = []
                suppress_nl = False
                while not self.at_nl():
                    if self.accept_kw("!"):
                        suppress_nl = True
                        break
                    exprs.append(self.parse_expr(effective_locals))
                for ex in exprs:
                    lines.append(f"  lol_print({ex});")
                if not suppress_nl:
                    lines.append('  putchar(\'\\n\');')
                continue

            if t.kind == "KW" and t.value == "O RLY?":
                self.next()
                self.eat_nl()
                self.expect_kw("YA RLY")
                self.eat_nl()
                ya_body = self.parse_block({"MEBBE", "NO WAI", "OIC"}, locals_set, fn_local_decls, in_function)
                lines.append("  if (lol_truthy(v_IT)) {")
                lines.append(ya_body)
                while self.accept_kw("MEBBE"):
                    cond = self.parse_expr(effective_locals)
                    self.eat_nl()
                    m_body = self.parse_block({"MEBBE", "NO WAI", "OIC"}, locals_set, fn_local_decls, in_function)
                    lines.append(f"  }} else if (lol_truthy({cond})) {{")
                    lines.append(m_body)
                if self.accept_kw("NO WAI"):
                    self.eat_nl()
                    nw_body = self.parse_block({"OIC"}, locals_set, fn_local_decls, in_function)
                    lines.append("  } else {")
                    lines.append(nw_body)
                self.expect_kw("OIC")
                lines.append("  }")
                continue

            if t.kind == "KW" and t.value == "IM IN YR":
                self.next()
                _loop_label = self.next().value
                op_kind = None
                loop_var = None
                if self.accept_kw("UPPIN"):
                    op_kind = "UPPIN"
                elif self.accept_kw("NERFIN"):
                    op_kind = "NERFIN"
                if op_kind:
                    self.expect_kw("YR")
                    loop_var = self.next().value

                loop_cvar = None
                if loop_var:
                    if locals_set is None:
                        loop_cvar = self._declare_var(loop_var, None)
                    else:
                        already = loop_var in locals_set
                        loop_cvar = self._declare_var(loop_var, locals_set)
                        if not already and fn_local_decls is not None:
                            decl = f"  LolVal {loop_cvar} = lol_int(0);"
                            if decl not in fn_local_decls:
                                fn_local_decls.append(decl)
                    lines.append(f"  {loop_cvar} = lol_int(0);")

                cond_kind = None
                cond_expr = None
                if self.accept_kw("TIL"):
                    cond_kind = "TIL"
                    cond_expr = self.parse_expr(effective_locals)
                elif self.accept_kw("WILE"):
                    cond_kind = "WILE"
                    cond_expr = self.parse_expr(effective_locals)
                self.eat_nl()

                body = self.parse_block({"IM OUTTA YR"}, locals_set, fn_local_decls, in_function)
                self.expect_kw("IM OUTTA YR")
                if not self.at_nl():
                    self.next()

                if cond_kind == "TIL":
                    lines.append(f"  while (!lol_truthy({cond_expr})) {{")
                elif cond_kind == "WILE":
                    lines.append(f"  while (lol_truthy({cond_expr})) {{")
                else:
                    lines.append("  while (1) {")
                lines.append(body)
                if op_kind == "UPPIN" and loop_cvar:
                    lines.append(f"  {loop_cvar} = lol_add({loop_cvar}, lol_int(1));")
                elif op_kind == "NERFIN" and loop_cvar:
                    lines.append(f"  {loop_cvar} = lol_sub({loop_cvar}, lol_int(1));")
                lines.append("  }")
                continue

            if t.kind == "KW" and t.value == "GTFO":
                self.next()
                lines.append("  break;")
                continue

            if t.kind == "KW" and t.value == "FOUND YR":
                self.next()
                e = self.parse_expr(effective_locals)
                lines.append(f"  return {e};")
                continue

            # Statement starting with IDENT: assignment, slot declaration/assignment, or bare expr
            if t.kind == "IDENT":
                ident = self.peek(0).value
                tok1 = self.peek(1)
                if tok1 and tok1.kind == "KW" and tok1.value == "R":
                    self.next()
                    self.next()
                    rhs = self.parse_expr(effective_locals)
                    cvar = self._var_c(ident, effective_locals)
                    lines.append(f"  {cvar} = {rhs};")
                    continue
                if tok1 and tok1.kind == "KW" and tok1.value == "HAS A":
                    self.next()
                    self.next()
                    cvar = self._var_c(ident, effective_locals)
                    if self.accept_kw("SRS"):
                        key_e = self.parse_expr(effective_locals)
                    else:
                        slot = self.next()
                        sb = slot.value.encode("utf-8")
                        key_e = f"lol_str({_c_str_literal(sb)}, {len(sb)})"
                    self.expect_kw("ITZ")
                    val_e = self.parse_expr(effective_locals)
                    lines.append(f"  lol_bukkit_set({cvar}, {key_e}, {val_e});")
                    continue
                if tok1 and tok1.kind == "OP" and tok1.value == "'Z":
                    # Look ahead to see if this line has top-level R
                    save_pos = self.pos
                    self.next()
                    self.next()
                    cvar = self._var_c(ident, effective_locals)
                    if self.accept_kw("SRS"):
                        key_e = self.parse_expr(effective_locals)
                    else:
                        slot = self.next()
                        sb = slot.value.encode("utf-8")
                        key_e = f"lol_str({_c_str_literal(sb)}, {len(sb)})"
                    if self.accept_kw("R"):
                        val_e = self.parse_expr(effective_locals)
                        lines.append(f"  lol_bukkit_set({cvar}, {key_e}, {val_e});")
                        continue
                    self.pos = save_pos

            # Otherwise bare expression -> sets IT
            expr_c = self.parse_expr(effective_locals)
            lines.append(f"  v_IT = {expr_c};")

        return "\n".join(lines)


C_PREAMBLE = r"""#include <inttypes.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef enum {
  T_NOOB = 0,
  T_INT,
  T_FLOAT,
  T_STR,
  T_BOOL,
  T_BUKKIT,
  T_FILE
} LolType;

typedef struct LolBukkit LolBukkit;

typedef struct {
  LolType type;
  union {
    int64_t i;
    double f;
    struct {
      const char *s;
      size_t len;
    } str;
    LolBukkit *b;
    FILE *fp;
  };
} LolVal;

typedef struct {
  char *key;
  size_t key_len;
  LolVal val;
} LolKV;

struct LolBukkit {
  LolVal *arr;
  size_t arr_cap;
  LolKV *kvs;
  size_t kv_len;
  size_t kv_cap;
};

static char lol_arena[4 * 1024 * 1024];
static size_t lol_arena_used = 0;

static inline char *lol_alloc(size_t n) {
  if (lol_arena_used + n <= sizeof(lol_arena)) {
    char *p = lol_arena + lol_arena_used;
    lol_arena_used += (n + 7) & ~(size_t)7;
    return p;
  }
  return (char *)malloc(n);
}

static inline LolVal lol_noob(void) {
  LolVal v;
  v.type = T_NOOB;
  v.i = 0;
  return v;
}

static inline LolVal lol_int(int64_t x) {
  LolVal v;
  v.type = T_INT;
  v.i = x;
  return v;
}

static inline LolVal lol_float(double x) {
  LolVal v;
  v.type = T_FLOAT;
  v.f = x;
  return v;
}

static inline LolVal lol_bool(int b) {
  LolVal v;
  v.type = T_BOOL;
  v.i = b ? 1 : 0;
  return v;
}

static inline LolVal lol_str(const char *s, size_t len) {
  LolVal v;
  v.type = T_STR;
  v.str.s = s;
  v.str.len = len;
  return v;
}

static inline int lol_truthy(LolVal v) {
  switch (v.type) {
    case T_NOOB: return 0;
    case T_INT:
    case T_BOOL: return v.i != 0;
    case T_FLOAT: return v.f != 0.0;
    case T_STR: return v.str.len > 0;
    case T_BUKKIT:
    case T_FILE: return 1;
  }
  return 0;
}

static inline int64_t lol_as_int(LolVal v) {
  if (v.type == T_INT || v.type == T_BOOL) return v.i;
  if (v.type == T_FLOAT) return (int64_t)v.f;
  if (v.type == T_STR) return strtoll(v.str.s, NULL, 10);
  return 0;
}

static inline double lol_as_float(LolVal v) {
  if (v.type == T_FLOAT) return v.f;
  if (v.type == T_INT || v.type == T_BOOL) return (double)v.i;
  if (v.type == T_STR) return strtod(v.str.s, NULL);
  return 0.0;
}

static inline LolVal lol_to_numbr(LolVal v) { return lol_int(lol_as_int(v)); }
static inline LolVal lol_to_numbar(LolVal v) { return lol_float(lol_as_float(v)); }

static inline LolVal lol_to_yarn(LolVal v) {
  if (v.type == T_STR) return v;
  char *buf = lol_alloc(64);
  int n = 0;
  if (v.type == T_INT) n = snprintf(buf, 64, "%" PRId64, v.i);
  else if (v.type == T_FLOAT) n = snprintf(buf, 64, "%g", v.f);
  else if (v.type == T_BOOL) n = snprintf(buf, 64, "%s", v.i ? "WIN" : "FAIL");
  else buf[0] = '\0';
  return lol_str(buf, (size_t)(n > 0 ? n : 0));
}

static inline LolVal lol_add(LolVal a, LolVal b) {
  if (a.type == T_FLOAT || b.type == T_FLOAT) return lol_float(lol_as_float(a) + lol_as_float(b));
  return lol_int(lol_as_int(a) + lol_as_int(b));
}

static inline LolVal lol_sub(LolVal a, LolVal b) {
  if (a.type == T_FLOAT || b.type == T_FLOAT) return lol_float(lol_as_float(a) - lol_as_float(b));
  return lol_int(lol_as_int(a) - lol_as_int(b));
}

static inline LolVal lol_mul(LolVal a, LolVal b) {
  if (a.type == T_FLOAT || b.type == T_FLOAT) return lol_float(lol_as_float(a) * lol_as_float(b));
  return lol_int(lol_as_int(a) * lol_as_int(b));
}

static inline LolVal lol_div(LolVal a, LolVal b) {
  if (a.type == T_FLOAT || b.type == T_FLOAT) return lol_float(lol_as_float(a) / lol_as_float(b));
  return lol_int(lol_as_int(a) / lol_as_int(b));
}

static inline LolVal lol_mod(LolVal a, LolVal b) {
  return lol_int(lol_as_int(a) % lol_as_int(b));
}

static inline LolVal lol_min(LolVal a, LolVal b) {
  if (a.type == T_FLOAT || b.type == T_FLOAT) {
    double x = lol_as_float(a), y = lol_as_float(b);
    return lol_float(x < y ? x : y);
  }
  int64_t x = lol_as_int(a), y = lol_as_int(b);
  return lol_int(x < y ? x : y);
}

static inline LolVal lol_max(LolVal a, LolVal b) {
  if (a.type == T_FLOAT || b.type == T_FLOAT) {
    double x = lol_as_float(a), y = lol_as_float(b);
    return lol_float(x > y ? x : y);
  }
  int64_t x = lol_as_int(a), y = lol_as_int(b);
  return lol_int(x > y ? x : y);
}

static inline int lol_is_eq(LolVal a, LolVal b) {
  if (a.type == T_INT && b.type == T_INT) return a.i == b.i;
  if (a.type == T_STR && b.type == T_STR) {
    return a.str.len == b.str.len && memcmp(a.str.s, b.str.s, a.str.len) == 0;
  }
  if ((a.type == T_FLOAT || a.type == T_INT) && (b.type == T_FLOAT || b.type == T_INT)) {
    return lol_as_float(a) == lol_as_float(b);
  }
  if (a.type == T_BOOL && b.type == T_BOOL) return (a.i != 0) == (b.i != 0);
  if (a.type == T_NOOB && b.type == T_NOOB) return 1;
  return 0;
}

static inline LolVal lol_eq(LolVal a, LolVal b) { return lol_bool(lol_is_eq(a, b)); }
static inline LolVal lol_neq(LolVal a, LolVal b) { return lol_bool(!lol_is_eq(a, b)); }
static inline LolVal lol_and(LolVal a, LolVal b) { return lol_bool(lol_truthy(a) && lol_truthy(b)); }
static inline LolVal lol_or(LolVal a, LolVal b) { return lol_bool(lol_truthy(a) || lol_truthy(b)); }
static inline LolVal lol_xor(LolVal a, LolVal b) { return lol_bool(lol_truthy(a) != lol_truthy(b)); }

static inline LolVal lol_smoosh2(LolVal a, LolVal b) {
  LolVal sa = lol_to_yarn(a), sb = lol_to_yarn(b);
  size_t tot = sa.str.len + sb.str.len;
  char *buf = lol_alloc(tot + 1);
  if (sa.str.len) memcpy(buf, sa.str.s, sa.str.len);
  if (sb.str.len) memcpy(buf + sa.str.len, sb.str.s, sb.str.len);
  buf[tot] = '\0';
  return lol_str(buf, tot);
}

static inline LolVal lol_bukkit_new(void) {
  LolBukkit *bk = (LolBukkit *)calloc(1, sizeof(LolBukkit));
  bk->arr_cap = 1024;
  bk->arr = (LolVal *)calloc(bk->arr_cap, sizeof(LolVal));
  LolVal v;
  v.type = T_BUKKIT;
  v.b = bk;
  return v;
}

static inline LolVal lol_bukkit_get(LolVal obj, LolVal key) {
  if (obj.type != T_BUKKIT) return lol_noob();
  LolBukkit *bk = obj.b;
  if (key.type == T_INT && key.i >= 0 && (size_t)key.i < bk->arr_cap) {
    return bk->arr[key.i];
  }
  LolVal sk = lol_to_yarn(key);
  for (size_t i = 0; i < bk->kv_len; i++) {
    if (bk->kvs[i].key_len == sk.str.len && memcmp(bk->kvs[i].key, sk.str.s, sk.str.len) == 0) {
      return bk->kvs[i].val;
    }
  }
  return lol_noob();
}

static inline void lol_bukkit_set(LolVal obj, LolVal key, LolVal val) {
  if (obj.type != T_BUKKIT) return;
  LolBukkit *bk = obj.b;
  if (key.type == T_INT && key.i >= 0 && key.i < 1048576) {
    size_t idx = (size_t)key.i;
    if (idx >= bk->arr_cap) {
      size_t nc = bk->arr_cap * 2;
      while (nc <= idx) nc *= 2;
      bk->arr = (LolVal *)realloc(bk->arr, nc * sizeof(LolVal));
      memset(bk->arr + bk->arr_cap, 0, (nc - bk->arr_cap) * sizeof(LolVal));
      bk->arr_cap = nc;
    }
    bk->arr[idx] = val;
    return;
  }
  LolVal sk = lol_to_yarn(key);
  for (size_t i = 0; i < bk->kv_len; i++) {
    if (bk->kvs[i].key_len == sk.str.len && memcmp(bk->kvs[i].key, sk.str.s, sk.str.len) == 0) {
      bk->kvs[i].val = val;
      return;
    }
  }
  if (bk->kv_len == bk->kv_cap) {
    bk->kv_cap = bk->kv_cap ? bk->kv_cap * 2 : 16;
    bk->kvs = (LolKV *)realloc(bk->kvs, bk->kv_cap * sizeof(LolKV));
  }
  char *kcopy = (char *)malloc(sk.str.len + 1);
  memcpy(kcopy, sk.str.s, sk.str.len);
  kcopy[sk.str.len] = '\0';
  bk->kvs[bk->kv_len++] = (LolKV){kcopy, sk.str.len, val};
}

static inline LolVal lol_stdio_open(LolVal path, LolVal mode) {
  LolVal sp = lol_to_yarn(path);
  LolVal sm = lol_to_yarn(mode);
  LolVal v;
  v.type = T_FILE;
  v.fp = fopen(sp.str.s, sm.str.s);
  return v;
}

static inline LolVal lol_stdio_luk(LolVal file, LolVal cnt) {
  if (file.type != T_FILE || !file.fp) return lol_str("", 0);
  int64_t n = lol_as_int(cnt);
  if (n <= 0) return lol_str("", 0);
  char *buf = lol_alloc((size_t)n + 1);
  size_t r = fread(buf, 1, (size_t)n, file.fp);
  buf[r] = '\0';
  return lol_str(buf, r);
}

static inline LolVal lol_stdio_close(LolVal file) {
  if (file.type == T_FILE && file.fp) {
    fclose(file.fp);
  }
  return lol_noob();
}

static inline void lol_print(LolVal v) {
  if (v.type == T_INT) printf("%" PRId64, v.i);
  else if (v.type == T_FLOAT) printf("%g", v.f);
  else if (v.type == T_STR) fwrite(v.str.s, 1, v.str.len, stdout);
  else if (v.type == T_BOOL) printf("%s", v.i ? "WIN" : "FAIL");
}
"""


def compile_lol_to_c(source: str) -> str:
    tokens = tokenize(source)
    comp = Compiler(tokens)
    main_body = comp.parse_block({"KTHXBYE"}, None, None, False)

    out_parts = [C_PREAMBLE]
    for g in comp.globals:
        out_parts.append(f"static LolVal g_{g};")
    out_parts.append("")

    # Forward declarations
    for fname, params, _ in comp.functions:
        plist = ", ".join(f"LolVal l_{p}" for p in params) or "void"
        out_parts.append(f"static LolVal fn_{fname}({plist});")
    out_parts.append("")

    # Function definitions
    for fname, params, body in comp.functions:
        plist = ", ".join(f"LolVal l_{p}" for p in params) or "void"
        out_parts.append(f"static LolVal fn_{fname}({plist}) {{")
        out_parts.append("  LolVal v_IT = lol_noob(); (void)v_IT;")
        out_parts.append(body)
        out_parts.append("  return v_IT;")
        out_parts.append("}\n")

    out_parts.append("int main(void) {")
    out_parts.append("  LolVal v_IT = lol_noob(); (void)v_IT;")
    for g in comp.globals:
        out_parts.append(f"  g_{g} = lol_noob();")
    out_parts.append(main_body)
    out_parts.append("  return 0;")
    out_parts.append("}")
    return "\n".join(out_parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile LOLCODE 1.4 source to native binary via C99.")
    parser.add_argument("input", type=Path, help="Input .lol file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output executable path")
    parser.add_argument("--emit-c", type=Path, help="Optional path to keep generated .c file")
    args = parser.parse_args()

    src = args.input.read_text(encoding="utf-8")
    c_code = compile_lol_to_c(src)
    args.output.parent.mkdir(parents=True, exist_ok=True)

    if args.emit_c:
        args.emit_c.parent.mkdir(parents=True, exist_ok=True)
        args.emit_c.write_text(c_code, encoding="utf-8")
        c_path = args.emit_c
        tmp_ctx = None
    else:
        tmp_ctx = tempfile.NamedTemporaryFile(mode="w", suffix=".c", encoding="utf-8", delete=False)
        tmp_ctx.write(c_code)
        tmp_ctx.close()
        c_path = Path(tmp_ctx.name)

    try:
        subprocess.run(
            ["gcc", "-O3", "-march=native", "-Wall", str(c_path), "-o", str(args.output), "-lm"],
            check=True,
        )
    finally:
        if tmp_ctx is not None and c_path.exists():
            os.unlink(c_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
