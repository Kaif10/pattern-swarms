def encode(s):
    out = []
    i = 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i]:
            j += 1
        out.append(f"{j - i}{s[i]}")
        i = j
    return "".join(out)


def decode(s):
    out = []
    count = ""
    for ch in s:
        if ch.isdigit():
            count += ch
        else:
            if not count:
                raise ValueError("missing count")
            out.append(ch * int(count))
            count = ""
    if count:
        raise ValueError("dangling count")
    return "".join(out)
