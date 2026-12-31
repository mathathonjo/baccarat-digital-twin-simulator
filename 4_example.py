"""
程式 4：影片裡「閒八、莊九」那個例子，一局一局看。

不用安裝任何套件，直接執行：

    python 4_example.py

它會重新發出 1 號玩家的第一靴牌，跟影片裡的牌一模一樣。
把 SHOE 改成 2、3、4……就可以看 1 號玩家後面的牌靴。
"""
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")      # 讓中文在各種電腦都能正常顯示

# ───────────── 可以自己改的設定 ─────────────
SHOE = 1                # 看 1 號玩家的第幾靴牌（1 到 44，每天兩靴）
SHOW_ALL = False        # 改成 True：把整靴牌每一局都印出來
# ──────────────────────────────────────────

SEED = 1000             # 跟程式 2 一樣的亂數種子
BIT64 = (1 << 64) - 1
NAMES = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


class Random:
    """跟程式 2 一樣的亂數產生器（xoshiro256**）。"""
    def __init__(self, seed):
        self.s, x = [], seed
        for _ in range(4):
            x = (x + 0x9E3779B97F4A7C15) & BIT64
            z = ((x ^ x >> 30) * 0xBF58476D1CE4E5B9) & BIT64
            z = ((z ^ z >> 27) * 0x94D049BB133111EB) & BIT64
            self.s.append(z ^ z >> 31)

    @staticmethod
    def rotate(x, k):
        return (x << k | x >> 64 - k) & BIT64

    def next(self):
        s = self.s
        out = self.rotate(s[1] * 5 & BIT64, 7) * 9 & BIT64
        t = s[1] << 17 & BIT64
        s[2] ^= s[0]; s[3] ^= s[1]; s[1] ^= s[2]; s[0] ^= s[3]
        s[2] ^= t
        s[3] = self.rotate(s[3], 45)
        return out


def shuffle(cards, rng):
    spare = None
    for i in range(len(cards) - 1, 0, -1):
        if spare is None:
            r = rng.next()
            x, spare = r & 0xFFFFFFFF, r >> 32
        else:
            x, spare = spare, None
        j = x * (i + 1) >> 32
        cards[i], cards[j] = cards[j], cards[i]


def point(card):
    return card + 1 if card < 9 else 0


def total(cards):
    return sum(point(c) for c in cards) % 10


def banker_draws(banker, third):
    if third is None:
        return banker <= 5
    return (banker <= 2
            or banker == 3 and third != 8
            or banker == 4 and 2 <= third <= 7
            or banker == 5 and 4 <= third <= 7
            or banker == 6 and 6 <= third <= 7)


def play_shoe(cards):
    """回傳每一局的（閒家的牌, 莊家的牌）。"""
    pos = 1 + (point(cards[0]) or 10)             # 開新靴先翻一張，再照點數棄牌
    hands, last_hand = [], False
    while True:
        p, b = [cards[pos], cards[pos + 2]], [cards[pos + 1], cards[pos + 3]]
        pos += 4
        bt = total(b)
        if total(p) < 8 and bt < 8:
            third = None
            if total(p) <= 5:
                p.append(cards[pos]); pos += 1
                third = point(p[2])
            if banker_draws(bt, third):
                b.append(cards[pos]); pos += 1
        hands.append((p, b))
        if last_hand:
            return hands
        last_hand = len(cards) - pos <= 14        # 剩 14 張以下，再打最後一局


def show(i, hands):
    p, b = hands[i]
    name = lambda cards: " ".join(NAMES[c] for c in cards)
    who = winner(hands[i])
    return f"第 {i + 1:2d} 局　閒 {total(p)} 點（{name(p)}）　莊 {total(b)} 點（{name(b)}）　{'和局' if who == '和' else who + '贏'}"


def winner(hand):
    p, b = total(hand[0]), total(hand[1])
    return "莊" if b > p else "閒" if p > b else "和"


def main():
    rng, cards = Random(SEED), [i % 13 for i in range(416)]
    for k in range(SHOE):
        shuffle(cards, rng)
        if k < SHOE - 1:
            for _ in range(6):                    # 程式 2 每靴另外用 6 個亂數來丟硬幣
                rng.next()
    hands = play_shoe(cards)
    print(f"\n1 號玩家的第 {SHOE} 靴牌，共 {len(hands)} 局\n")
    if SHOW_ALL:
        for i in range(len(hands)):
            print(show(i, hands))
        print()

    seen, previous, found = {}, None, 0
    for i, hand in enumerate(hands[:-1]):
        who = winner(hand)
        if who == "和":                           # 和局不算，直接跳過
            continue
        if previous is not None:
            seen.setdefault(previous[0], []).append((previous[1], i, who))
        pair = total(hand[0]), total(hand[1])
        before = seen.get(pair, [])
        if len(before) >= 2 and len({w for _, _, w in before}) == 1:
            found += 1
            side, result = before[0][2], winner(hands[i + 1])
            print(f"── 切入點 {found}：閒 {pair[0]} 莊 {pair[1]} ──")
            for first, after, w in before:
                print(f"{show(first, hands)}\n　　→ 之後：{show(after, hands)}")
            print(f"{show(i, hands)}　← 又出現了")
            print(f"　　→ 押「{side}」：{show(i + 1, hands)}")
            print(f"　　→ {'和局，退回' if result == '和' else '猜中' if result == side else '猜錯'}\n")
        previous = pair, i
    print(f"這一靴共有 {found} 個切入點。一個例子不能證明什麼，要看程式 2 的兩千三百多萬次。\n")


if __name__ == "__main__":
    main()
