"""
程式 1：課程說的「切入點」，到底準不準？

不用安裝任何套件，直接執行：

    python 1_signal.py

它會一直發牌，每次出現切入點，就照課程的規則押下一局，再記下有沒有猜中。
想改規則，只要改下面「可以自己改的設定」，存檔後再執行一次。
"""
import math
import random
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")      # 讓中文在各種電腦都能正常顯示

# ───────────── 可以自己改的設定 ─────────────
SHOES = 50_000          # 發幾靴牌。越多越準，也越久（5 萬靴約 15 至 60 秒）
TIMES_BEFORE_BET = 2    # 同一組點數要先出現幾次，而且結果都一樣，才開始押。2 就是「第三次出現才押」
SAME_CARDS = False      # 改成 True：不只點數一樣，連每張牌的點數都要一樣（很少見，SHOES 要加到 50 萬）
CARDS_LEFT = 14         # 切牌卡放在倒數第幾張，看到它之後再打最後一局。1 副牌是 52，2 副牌是 104。不要小於 14
SHOW_EXAMPLES = 3       # 印出幾個切入點給你看
SEED = 2026             # 亂數種子。換一個數字，就會發出不同的牌
# ──────────────────────────────────────────

if CARDS_LEFT < 14:
    sys.exit("CARDS_LEFT 不能小於 14，不然最後一局可能不夠牌。")

BANKER, PLAYER, TIE = "莊", "閒", "和"


def new_shoe():
    """8 副牌洗勻。A 是 1 點，2 到 9 照牌面，10、J、Q、K 都是 0 點。"""
    cards = [1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 0, 0, 0] * 4 * 8      # 416 張
    random.shuffle(cards)
    return cards


def banker_draws(banker, third):
    """莊家要不要補牌。third 是閒家補的那張，閒家沒補就是 None。"""
    if third is None:
        return banker <= 5
    return (banker <= 2
            or banker == 3 and third != 8
            or banker == 4 and 2 <= third <= 7
            or banker == 5 and 4 <= third <= 7
            or banker == 6 and 6 <= third <= 7)


def play_hand(cards):
    """照標準百家樂規則發一局牌，回傳（閒幾點, 莊幾點, 誰贏, 用了哪些牌）。"""
    p1, b1, p2, b2 = cards.pop(), cards.pop(), cards.pop(), cards.pop()
    player, banker = (p1 + p2) % 10, (b1 + b2) % 10
    p3 = b3 = None
    if player < 8 and banker < 8:                 # 有人 8 點或 9 點就不補牌
        if player <= 5:                           # 閒家 0 到 5 點要補一張
            p3 = cards.pop()
        if banker_draws(banker, p3):
            b3 = cards.pop()
        player = (player + (p3 or 0)) % 10
        banker = (banker + (b3 or 0)) % 10
    winner = BANKER if banker > player else PLAYER if player > banker else TIE
    return player, banker, winner, (min(p1, p2), max(p1, p2), p3, min(b1, b2), max(b1, b2), b3)


def play_shoe():
    """打完一整靴牌，回傳每一局的結果。"""
    cards = new_shoe()
    burn = cards.pop()                            # 開新靴先翻一張，再照點數棄牌
    for _ in range(burn if burn else 10):
        cards.pop()
    hands = []
    while len(cards) > CARDS_LEFT:
        hands.append(play_hand(cards))
    hands.append(play_hand(cards))                # 看到切牌卡之後，再打最後一局
    return hands


def find_bets(hands):
    """照課程的規則，找出一靴牌裡所有的切入點。
    回傳很多個（在第幾局押, 押哪一邊, 之前是哪幾局）。局數從 0 開始算。"""
    seen = {}                                     # 每組點數：之前在第幾局出現過、下一局誰贏
    previous = None                               # 上一個不是和局的局
    bets = []
    for i, (player, banker, winner, cards) in enumerate(hands):
        if winner == TIE:                         # 和局不算，直接跳過
            continue
        if previous is not None:                  # 現在才知道「上一局之後是誰贏」，記下來
            seen.setdefault(previous[0], []).append((previous[1], winner))
        pair = cards if SAME_CARDS else (player, banker)
        before = seen.get(pair, [])
        results = {who for _, who in before}
        if len(before) >= TIMES_BEFORE_BET and len(results) == 1 and i + 1 < len(hands):
            bets.append((i + 1, results.pop(), [k for k, _ in before]))
        previous = (pair, i)
    return bets


def main():
    random.seed(SEED)
    signals = hits = ties = shown = all_hands = shoes_with = 0
    money = 0.0                                   # 每個切入點都押 100 元的總輸贏
    print(f"\n開始發牌：{SHOES:,} 靴……\n")
    for _ in range(SHOES):
        hands = play_shoe()
        all_hands += len(hands)
        bets = find_bets(hands)
        shoes_with += bool(bets)
        for where, side, before in bets:
            result = hands[where][2]
            if shown < SHOW_EXAMPLES:
                shown += 1
                print(f"切入點例子 {shown}：")
                for k in before + [where - 1]:
                    nxt = next(j for j in range(k + 1, len(hands)) if hands[j][2] != TIE or j == where)
                    p, b, _, _ = hands[k]
                    if k == where - 1:
                        word = "和局，退回" if result == TIE else "猜中" if result == side else "猜錯"
                        print(f"   第 {k + 1} 局又開出 閒{p} 莊{b}　→ 押「{side}」，第 {where + 1} 局開「{result}」：{word}\n")
                    else:
                        print(f"   第 {k + 1} 局開出 閒{p} 莊{b}　　→ 之後第 {nxt + 1} 局開「{hands[nxt][2]}」")
            if result == TIE:                     # 和局退回，不算輸贏
                ties += 1
                continue
            signals += 1
            if result == side:
                hits += 1
                money += 95 if side == BANKER else 100
            else:
                money -= 100

    if not signals:
        print("沒有出現任何切入點。請增加 SHOES。")
        return
    rate = hits / signals
    margin = 1 / math.sqrt(signals)               # 95% 的誤差範圍
    print("─" * 46)
    print(f"總共發了　　　　　：{all_hands:,} 局牌")
    print(f"切入點　　　　　　：{signals:,} 次（和局不算，另有 {ties:,} 次）")
    print(f"等得到切入點的牌靴：{shoes_with / SHOES:.1%}")
    print(f"猜中　　　　　　　：{hits:,} 次，{rate:.2%}")
    print(f"純靠運氣的正常範圍：{.5 - margin:.2%} 到 {.5 + margin:.2%}")
    print(f"每押 100 元平均輸贏：{money / (signals + ties):+.2f} 元")
    print("─" * 46)
    if abs(rate - .5) <= margin:
        print("結果：在正常範圍內，看不出跟丟硬幣有分別。")
    else:
        print("結果：這次稍微超出正常範圍。純靠運氣，每 20 次大約也會碰上 1 次。\n"
              "　　　請換幾個 SEED 再試。如果真的有規律，每次都應該偏同一邊。")
    if signals < 40_000:
        print("　　　切入點太少，誤差很大，這個數字還不能下結論。請增加 SHOES。")
    print("　　　押莊贏了只賠 95，所以要猜中約 50.6% 以上，長期才不會虧。")


if __name__ == "__main__":
    main()
