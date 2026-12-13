import os
import re


# Phan A
def phan_a(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    lines = content.splitlines()

    print("A1:", [l for l in lines if re.match(r"^[th].*re", l)])
    print("A2:", [l for l in lines if re.match(r"^.{20,}$", l)])
    print("A3:", [l for l in lines if re.search(r"\?!$", l)])
    print("A4:", [l for l in lines if re.match(r"^(?=.*a)(?=.*r)(?=.*s)(?=.*m)(?=.*l)", l)])
    print("A5 (khong chua ',' va '.'):", not re.search(r"[,\.]", content))
    print("A6:", [l for l in lines if re.search(r"\bmouse\b", l)])
    print("A7:", re.findall(r"\ba*b\b", content))
    print("A8:", re.findall(r"@([A-Za-z0-9.-]+\.[A-Za-z]{2,})", content))
    print("A9:", re.findall(r"<head>(.*?)</head>", content, re.DOTALL))


# Phan B
def kiem_tra_cau(s):
    if not re.match(r"^[A-Z][a-z]", s):
        return False
    if not re.search(r"(\.|[A-Z])$", s):
        return False
    if s != s.strip() or re.search(r" {2,}", s):
        return False
    if re.search(r"[A-Z]{2}", s):
        return False
    return True


# Phan C
def phan_c(text):
    words = text.split()
    print("C1:", [w for w in words if re.match(r"^(?=.*[a-z])(?=.*[0-9])[a-z0-9]+$", w)])
    print("C2:", [w for w in words if re.search(r"ab*", w)])
    print("C3:", [w for w in words if re.match(r"^a.*b$", w)])
    print("C4:", [w for w in words if re.match(r"^[a-z_]+$", w)])
    print("C5:", [w for w in words if re.match(r"^.{5}$", w)])
    print("C6:", [w for w in words if re.search(r"h", w)])
    print("C7:", [w for w in words if re.match(r"^[0-9]", w)])
    print("C8:", [re.sub(r"_", " ", w) for w in words if re.search(r"_", w)])
    print("C9:", re.sub(r"\b(\d{2})-(\d{2})-(\d{2})\b", r"\2-\1-\3", text))


# Phan D (Giai lai TH1 bang bieu thuc chinh quy)
def bai1(s1, s2):
    m1 = re.match(r"^(.{0,2})(.*)$", s1)
    m2 = re.match(r"^(.{0,2})(.*)$", s2)
    return m2.group(1) + m1.group(2) + " " + m1.group(1) + m2.group(2)


def bai2(s):
    return re.sub(r".(.?)", r"\1", s)


def bai3(s):
    words = re.findall(r"\S+", s)
    return {w: len(re.findall(rf"(?<!\S){re.escape(w)}(?!\S)", s)) for w in words}


def bai4(s):
    def shift(m):
        c = m.group(0)
        base = ord("a") if c.islower() else ord("A")
        return chr((ord(c) - base - 3) % 26 + base)
    return re.sub(r"[a-zA-Z]", shift, s)


def bai5(s, S):
    pat = "^[" + "".join(re.escape(str(x)) for x in S) + "]*$"
    return bool(re.match(pat, str(s)))


def bai6(s):
    return re.findall(r"\S+", s)


def bai7(s):
    for c in s:
        if len(re.findall(re.escape(c), s)) == 1:
            return c
    return "None"


def bai8(s):
    return re.sub(r"\s+", "", s)


def bai9(s):
    seen = set()
    for w in re.findall(r"\S+", s):
        if w in seen:
            return w
        seen.add(w)
    return None


def bai10(s):
    zeros = re.findall(r"0+", s)
    return max((len(z) for z in zeros), default=0)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FILE_REGEX = os.path.join(BASE_DIR, "regex_input.txt")

phan_a(FILE_REGEX)

print("\nB:", kiem_tra_cau("Hello world."))
print("B:", kiem_tra_cau("Hello  world."))
print("B:", kiem_tra_cau("HEllo world."))
print("B:", kiem_tra_cau("hello world."))
print("B:", kiem_tra_cau("Hello worlD"))

print()
phan_c("abc123 hello_world a12b 9lives house ab 12-31-26")

print("\nD1:", bai1("abc", "efg"))
print("D2:", bai2("python"))
print("D3:", bai3("no pain no gain"))
print("D4:", bai4("def"))
print("D5:", bai5("0011", {0, 1, 2}), bai5("123", {0, 1, 2}))
print("D6:", bai6("This is a list"))
print("D7:", bai7("abcdef"), bai7("abcabcdef"), bai7("aabbcc"))
print("D8:", bai8("a b c"))
print("D9:", bai9("ab ca bc ca ab bc"), bai9("ab ca bc ab"))
print("D10:", bai10("1110001110000"))
