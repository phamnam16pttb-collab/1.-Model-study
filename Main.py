import math
import numpy as np
import matplotlib.pyplot as plt

# BƯỚC 1. THÔNG SỐ PIN (giá trị điển hình của pin 12V - 10Ah)
C = 10.0          # Dung lượng danh định (Ah)
R0 = 0.020        # Nội trở tức thời (Ω)
R1 = 0.010        # Điện trở nhánh phân cực (Ω)
C1 = 3000.0       # Tụ nhánh phân cực (F)
k = 1.15          # Hệ số Peukert (xả càng nhanh càng hao)
Ak, Bk = 2.4, 10.0        # Sụt áp thêm ở cuối xả
A_ov, B_ov = 60.0, 8.0    # Quá thế khi sạc gần đầy
eta = 0.95        # Hiệu suất sạc (hao 5 %)
V_cat = 10.5      # Điện áp cắt khi xả (V)
V_cv = 14.4       # Điện áp giai đoạn CV (V)
V_float = 13.65   # Điện áp giai đoạn Float (V)
I_cc = 0.15 * C       # Dòng sạc CC = 1.5 A
I_cuoi = 0.02 * C     # Dòng kết thúc CV = 0.2 A
I_float = 0.015 * C   # Dòng Float = 0.15 A

# Điện áp hở mạch E theo mức điện còn lại SOC (0 = cạn, 1 = đầy)
SOC_BANG = [0.0, 0.25, 0.5, 0.75, 1.0]
E_BANG = [11.70, 11.95, 12.25, 12.55, 12.85]

def E(soc):
    """Điện áp hở mạch ứng với SOC (tra bảng)."""
    return np.interp(soc, SOC_BANG, E_BANG)

# BƯỚC 2. MÔ HÌNH: TÍNH PIN SAU MỖI BƯỚC THỜI GIAN dt (giây)
def tinh_buoc(soc, v1, I, dt):
    # (a) Dòng hiệu dụng
    if I > 0:                                   # đang xả: công thức Peukert
        I_hd = I * (I / (C / 20)) ** (k - 1)
    else:                                       # đang sạc: hao 5 %
        I_hd = eta * I

    # (b) Cập nhật mức điện còn lại SOC (giữ trong khoảng 0 đến 1)
    soc = soc - I_hd * dt / (3600 * C)
    soc = min(max(soc, 0.0), 1.0)

    # (c) Cập nhật điện áp "độ trễ" V1 của nhánh RC
    a = math.exp(-dt / (R1 * C1))
    v1 = v1 * a + R1 * I * (1 - a)

    # (d) Điện áp đo được ở hai cực pin
    V = E(soc) - I * R0 - v1
    if I > 0:
        V = V - Ak * (I / C) * math.exp(-Bk * soc)            # tụt áp cuối xả
    else:
        V = V - A_ov * (I / C) * math.exp(B_ov * (soc - 1))   # quá thế khi sạc
    return V, soc, v1

# BƯỚC 3. QUÁ TRÌNH XẢ (dòng không đổi)
def xa(I, dt=5):
    soc, v1, t = 1.0, 0.0, 0         # bắt đầu: pin đầy
    gio, volt = [], []
    while t < 60 * 3600:
        V, soc, v1 = tinh_buoc(soc, v1, I, dt)
        t = t + dt
        gio.append(t / 3600)
        volt.append(V)
        if V <= V_cat or soc <= 0:   # dừng khi chạm điện áp cắt hoặc hết điện
            break
    return gio, volt, I * t / 3600   # (thời gian, điện áp, số Ah lấy ra)

# BƯỚC 4. QUÁ TRÌNH SẠC (CC -> CV -> Float)
def sac(dt=10, gio_toi_da=24):
    soc, v1, t = 0.0, 0.0, 0         # bắt đầu: pin cạn
    che_do = "CC"
    gio, volt, dong, ten = [], [], [], []
    while t < gio_toi_da * 3600:
        if che_do == "CC":                                  # giữ dòng không đổi
            I = -I_cc
            V, soc, v1 = tinh_buoc(soc, v1, I, dt)
            if V >= V_cv:
                che_do = "CV"
        elif che_do == "CV":                                # giữ điện áp không đổi
            Rch = R0 + (A_ov / C) * math.exp(B_ov * (soc - 1))
            I = -min(I_cc, max((V_cv - E(soc) + v1) / Rch, 0))
            V_bo, soc, v1 = tinh_buoc(soc, v1, I, dt)
            V = V_cv
            if abs(I) <= I_cuoi or soc >= 0.995:
                che_do = "FLOAT"
        else:                                               # duy trì
            I = -I_float
            V = V_float
        t = t + dt
        gio.append(t / 3600)
        volt.append(V)
        dong.append(-I)              # đổi dấu để dòng sạc hiện số dương
        ten.append(che_do)
    return gio, volt, dong, ten

# BƯỚC 5. CHẠY VÀ VẼ ĐỒ THỊ
if __name__ == "__main__":
    plt.figure(figsize=(16, 4.5))

    # Hình 1: xả với nhiều dòng khác nhau
    plt.subplot(1, 3, 1)
    for gio_xa in [20, 10, 5, 2, 1]:
        I = C / gio_xa
        gio, volt, Ah = xa(I)
        plt.plot(gio, volt, label=f"{I:.2f} A ({Ah:.1f} Ah)")
        print(f"Xả {I:.1f} A: {gio[-1]:.2f} giờ, lấy ra {Ah:.2f} Ah")
    plt.title("Xả dòng không đổi (lý thuyết)")
    plt.xlabel("t (h)"); plt.ylabel("V"); plt.legend(); plt.grid(True)

    # Hình 2 và 3: sạc từ lúc cạn
    gio, volt, dong, ten = sac()
    t_cc = gio[ten.index("CV")]        # lúc kết thúc CC
    t_cv = gio[ten.index("FLOAT")]     # lúc kết thúc CV
    print(f"Sạc: CC kết thúc sau {t_cc:.2f} giờ, CV kết thúc sau {t_cv:.1f} giờ")

    plt.subplot(1, 3, 2)
    plt.plot(gio, volt)
    plt.title("Sạc CC-CV-float: Điện áp")
    plt.xlabel("t (h)"); plt.ylabel("V"); plt.grid(True)

    plt.subplot(1, 3, 3)
    plt.plot(gio, dong)
    plt.title("Sạc CC-CV-float: Dòng")
    plt.xlabel("t (h)"); plt.ylabel("A"); plt.grid(True)

    plt.tight_layout()
    plt.savefig("part2_theory_results.png", dpi=110)
    plt.show()
