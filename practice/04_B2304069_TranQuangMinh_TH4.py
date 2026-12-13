import os
import re

EPSILON = {"eps", "epsilon", "ε", "lambda", "λ", ""}


def tokenize(s, symbols):
    s = s.strip()
    if s in EPSILON:
        return ()
    if " " in s or "\t" in s:
        parts = s.split()
        return () if len(parts) == 1 and parts[0] in EPSILON else tuple(parts)
    syms = sorted((x for x in symbols if x), key=len, reverse=True)
    res, i = [], 0
    while i < len(s):
        hit = next((x for x in syms if s.startswith(x, i)), None)
        if hit:
            res.append(hit)
            i += len(hit)
        else:
            res.append(s[i])
            i += 1
    return tuple(res)


class Grammar:
    def __init__(self, V, T, P, S):
        self.V = set(V)
        self.T = set(T)
        self.P = list(P)
        self.S = S

    def is_cfg(self):
        if self.S not in self.V or (self.V & self.T):
            return False
        all_sym = self.V | self.T
        return all(
            len(lhs) == 1 and lhs[0] in self.V and all(x in all_sym for x in rhs)
            for lhs, rhs in self.P
        )

    def is_right_linear(self):
        if not self.is_cfg():
            return False
        for _, rhs in self.P:
            if not rhs:
                continue
            if any(x not in self.T for x in rhs[:-1]):
                return False
            if rhs[-1] not in self.T and rhs[-1] not in self.V:
                return False
        return True

    def is_left_linear(self):
        if not self.is_cfg():
            return False
        for _, rhs in self.P:
            if not rhs:
                continue
            if any(x not in self.T for x in rhs[1:]):
                return False
            if rhs[0] not in self.T and rhs[0] not in self.V:
                return False
        return True

    def kiem_tra_tuyen_tinh(self):
        r, l = self.is_right_linear(), self.is_left_linear()
        if r and l:
            return "Tuyen tinh phai va Tuyen tinh trai"
        if r:
            return "Tuyen tinh phai"
        if l:
            return "Tuyen tinh trai"
        return "Khong phai van pham tuyen tinh trai/phai"

    def is_regular(self):
        return self.is_right_linear() or self.is_left_linear()

    def _run_right_linear(self, tokens):
        tf = {}
        cnt = 0
        ACCEPT = "__ACCEPT__"

        def add(u, sym, v):
            tf.setdefault((u, sym), set()).add(v)

        for lhs, rhs in self.P:
            src = lhs[0]
            if not rhs:
                add(src, None, ACCEPT)
                continue
            end = rhs[-1] if rhs[-1] in self.V else ACCEPT
            terms = rhs[:-1] if rhs[-1] in self.V else rhs
            if not terms:
                add(src, None, end)
            else:
                cur = src
                for x in terms[:-1]:
                    nxt = f"__q{cnt}"
                    cnt += 1
                    add(cur, x, nxt)
                    cur = nxt
                add(cur, terms[-1], end)

        def eps_closure(states):
            res, st = set(states), list(states)
            while st:
                u = st.pop()
                for v in tf.get((u, None), ()):
                    if v not in res:
                        res.add(v)
                        st.append(v)
            return res

        cur = eps_closure({self.S})
        for tok in tokens:
            nxt = set()
            for u in cur:
                nxt.update(tf.get((u, tok), ()))
            cur = eps_closure(nxt)
            if not cur:
                return False
        return ACCEPT in cur

    def _run_cfg(self, tokens):
        nullable = set()
        changed = True
        while changed:
            changed = False
            for lhs, rhs in self.P:
                if lhs[0] not in nullable and all(x in nullable for x in rhs):
                    nullable.add(lhs[0])
                    changed = True

        n = len(tokens)
        chart = [[] for _ in range(n + 1)]
        seen = [set() for _ in range(n + 1)]

        def add(k, item):
            if item not in seen[k]:
                seen[k].add(item)
                chart[k].append(item)

        add(0, ("__START__", (self.S,), 0, 0))
        for k in range(n + 1):
            i = 0
            while i < len(chart[k]):
                lhs, rhs, dot, org = chart[k][i]
                i += 1
                if dot < len(rhs):
                    sym = rhs[dot]
                    if sym in self.V:
                        for p_lhs, p_rhs in self.P:
                            if p_lhs[0] == sym:
                                add(k, (p_lhs[0], p_rhs, 0, k))
                        if sym in nullable:
                            add(k, (lhs, rhs, dot + 1, org))
                    elif k < n and tokens[k] == sym:
                        add(k + 1, (lhs, rhs, dot + 1, org))
                else:
                    for p_lhs, p_rhs, p_dot, p_org in chart[org]:
                        if p_dot < len(p_rhs) and p_rhs[p_dot] == lhs:
                            add(k, (p_lhs, p_rhs, p_dot + 1, p_org))

        return ("__START__", (self.S,), 1, 0) in seen[n]

    def accepts(self, s):
        if s == "":
            tokens = []
        elif all(len(t) == 1 for t in self.T):
            tokens = list(s)
        else:
            tokens = s.split() if (" " in s.strip()) else list(tokenize(s, self.T))

        if any(t not in self.T for t in tokens):
            return False

        if self.is_right_linear():
            return self._run_right_linear(tokens)
        if self.is_left_linear():
            rev_P = [(lhs, tuple(reversed(rhs))) for lhs, rhs in self.P]
            return Grammar(self.V, self.T, rev_P, self.S)._run_right_linear(tokens[::-1])
        if self.is_cfg():
            return self._run_cfg(tokens)
        return False


def parse_grammar(lines):
    V = {x for x in re.split(r"[, \t]+", lines[0].strip()) if x}
    T = {x for x in re.split(r"[, \t]+", lines[1].strip()) if x}
    S = lines[2].strip()
    P = []
    for line in lines[3:]:
        if "->" not in line:
            continue
        left, right = line.split("->", 1)
        lhs = tokenize(left, V | T)
        for alt in right.split("|"):
            P.append((lhs, tokenize(alt, V | T)))
    return Grammar(V, T, P, S)


def doc_van_pham_tu_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
    return parse_grammar(lines)


def nhap_van_pham_tu_ban_phim():
    v = input("Nhap V: ")
    t = input("Nhap T: ")
    s = input("Nhap S: ")
    lines = [v, t, s]
    while True:
        line = input("Nhap luat sinh (hoac Enter de dung): ").strip()
        if not line:
            break
        lines.append(line)
    return parse_grammar(lines)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_GRAMMAR = os.path.join(BASE_DIR, "grammar_input.txt")

g_file = doc_van_pham_tu_file(FILE_GRAMMAR)
print("Bai 1 (file):", g_file.kiem_tra_tuyen_tinh())
print("Bai 2 (file):", g_file.is_regular())
for s in ["", "ab", "aaab", "bbba", "aa", "abc"]:
    print(f"Bai 3 ('{s}'):", g_file.accepts(s))

g_left = parse_grammar(["S, B", "a, b", "S", "S -> Sa | Bb | a", "B -> Ba | b"])
print("\nBai 1 (left):", g_left.kiem_tra_tuyen_tinh())
print("Bai 2 (left):", g_left.is_regular())
for s in ["a", "aaa", "bb", "bba", "bab", "ab", ""]:
    print(f"Bai 3 ('{s}'):", g_left.accepts(s))

g_cfg = parse_grammar(["S", "a, b", "S", "S -> aSb | eps"])
print("\nBai 1 (cfg):", g_cfg.kiem_tra_tuyen_tinh())
print("Bai 2 (cfg):", g_cfg.is_regular())
for s in ["", "ab", "aabb", "aaabbb", "aab", "aba"]:
    print(f"Bai 3 ('{s}'):", g_cfg.accepts(s))
