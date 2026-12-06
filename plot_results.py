import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(os.path.join(SCRIPT_DIR, "results", "conversion_log.csv")):
    RESULTS_DIR = os.path.join(SCRIPT_DIR, "results")
else:
    RESULTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "results"))

PLOTS_DIR = os.path.join(RESULTS_DIR, "plots")
os.makedirs(PLOTS_DIR, exist_ok=True)

def load_clean_csv(filename):
    df = pd.read_csv(os.path.join(RESULTS_DIR, filename))
    df.columns = df.columns.str.strip()
    return df

conv_df = load_clean_csv("conversion_log.csv")
res_df = load_clean_csv("resource_log.csv")
e2e_c2m_all = load_clean_csv("e2e_coap_to_mqtt.csv")

# Otomatis deteksi kolom waktu, CPU, dan Memori dengan fallback posisi kolom
res_ts_col = "timestamp" if "timestamp" in res_df.columns else res_df.columns[0]

cpu_matches = [c for c in res_df.columns if "cpu" in c.lower()]
cpu_col = cpu_matches[0] if cpu_matches else res_df.columns[1]

mem_matches = [c for c in res_df.columns if "mem" in c.lower()]
mem_col = mem_matches[0] if mem_matches else res_df.columns[2]

scenarios = [
    {"name": "MQTT_to_CoAP_10msg", "dir": "m2c", "rate": 10},
    {"name": "MQTT_to_CoAP_20msg", "dir": "m2c", "rate": 20},
    {"name": "CoAP_to_MQTT_10msg", "dir": "c2m", "rate": 10},
    {"name": "CoAP_to_MQTT_20msg", "dir": "c2m", "rate": 20},
]

summary_rows = []
missing_ids_report = {}

for sc in scenarios:
    rate = sc["rate"]
    prefix = f"{sc['dir']}-{rate}-"

    if sc["dir"] == "m2c":
        sent_df = load_clean_csv(f"sent_mqtt_to_coap_{rate}msg.csv")
        e2e_df = load_clean_csv(f"e2e_mqtt_to_coap_{rate}msg.csv")
        conv_sc = conv_df[conv_df["id"].astype(str).str.startswith(prefix)].copy()
        received_ids = set(conv_sc["id"].astype(str))
    else:
        sent_df = load_clean_csv(f"sent_coap_to_mqtt_{rate}msg.csv")
        conv_sc = conv_df[conv_df["id"].astype(str).str.startswith(prefix)].copy()
        e2e_df = e2e_c2m_all[e2e_c2m_all["id"].astype(str).str.startswith(prefix)].copy()
        received_ids = set(e2e_df["id"].astype(str))

    sent_ids = set(sent_df["id"].astype(str))
    n_sent = len(sent_ids)
    n_recv = len(received_ids)
    missing_ids = sorted(list(sent_ids - received_ids))
    missing_ids_report[sc["name"]] = missing_ids

    success_rate = (n_recv / n_sent * 100) if n_sent > 0 else 0.0
    loss_rate = ((n_sent - n_recv) / n_sent * 100) if n_sent > 0 else 0.0

    t_start = sent_df["sent_ts"].min()
    t_end = sent_df["sent_ts"].max() + 2.0
    res_sc = res_df[(res_df[res_ts_col] >= t_start) & (res_df[res_ts_col] <= t_end)].copy()

    avg_conv_delay = conv_sc["conv_delay"].mean() if not conv_sc.empty else np.nan
    avg_e2e_delay = e2e_df["e2e_delay"].mean() if not e2e_df.empty else np.nan

    cpu_mean = res_sc[cpu_col].mean() if not res_sc.empty else np.nan
    cpu_max = res_sc[cpu_col].max() if not res_sc.empty else np.nan
    cpu_p95 = np.percentile(res_sc[cpu_col], 95) if not res_sc.empty else np.nan

    mem_mean = res_sc[mem_col].mean() if not res_sc.empty else np.nan
    mem_max = res_sc[mem_col].max() if not res_sc.empty else np.nan
    mem_p95 = np.percentile(res_sc[mem_col], 95) if not res_sc.empty else np.nan

    summary_rows.append({
        "Skenario": sc["name"],
        "N_Dikirim": n_sent,
        "N_Diterima": n_recv,
        "Keberhasilan_Konversi (%)": round(success_rate, 2),
        "Conversion_Loss (%)": round(loss_rate, 2),
        "Rerata_Delay_Konversi (s)": round(avg_conv_delay, 6),
        "Rerata_Delay_E2E (s)": round(avg_e2e_delay, 6),
        "CPU_Rerata (%)": round(cpu_mean, 2),
        "CPU_Puncak (%)": round(cpu_max, 2),
        "CPU_P95 (%)": round(cpu_p95, 2),
        "Memori_Rerata (MB)": round(mem_mean, 2),
        "Memori_Puncak (MB)": round(mem_max, 2),
        "Memori_P95 (MB)": round(mem_p95, 2),
    })

    # 1. Grafik Delay Ujung ke Ujung per menit
    if not e2e_df.empty:
        e2e_df["menit"] = np.floor((e2e_df["sent_ts"] - t_start) / 60).astype(int) + 1
        e2e_df = e2e_df[e2e_df["menit"].between(1, 10)]
        e2e_per_min = e2e_df.groupby("menit")["e2e_delay"].mean().reindex(range(1, 11))

        plt.figure(figsize=(8, 4))
        plt.plot(e2e_per_min.index, e2e_per_min.values, marker="o", color="#1f77b4", linewidth=2)
        plt.title(f"Rerata Delay Ujung ke Ujung per Menit ({sc['name']})")
        plt.xlabel("Menit ke-")
        plt.ylabel("Delay Ujung ke Ujung (detik)")
        plt.xticks(range(1, 11))
        plt.grid(True, linestyle="--", alpha=0.6)
        plt.tight_layout()
        plt.savefig(os.path.join(PLOTS_DIR, f"grafik_e2e_{sc['name']}.png"), dpi=200)
        plt.close()

    # 2. Grafik Delay Konversi per menit
    if not conv_sc.empty:
        conv_sc["menit"] = np.floor((conv_sc["sent_ts"] - t_start) / 60).astype(int) + 1
        conv_sc = conv_sc[conv_sc["menit"].between(1, 10)]
        conv_per_min = conv_sc.groupby("menit")["conv_delay"].mean().reindex(range(1, 11))

        plt.figure(figsize=(8, 4))
        plt.plot(conv_per_min.index, conv_per_min.values, marker="s", color="#ff7f0e", linewidth=2)
        plt.title(f"Rerata Delay Konversi per Menit ({sc['name']})")
        plt.xlabel("Menit ke-")
        plt.ylabel("Delay Konversi (detik)")
        plt.xticks(range(1, 11))
        plt.grid(True, linestyle="--", alpha=0.6)
        plt.tight_layout()
        plt.savefig(os.path.join(PLOTS_DIR, f"grafik_conv_{sc['name']}.png"), dpi=200)
        plt.close()

    # 3. Grafik Penggunaan CPU per menit
    if not res_sc.empty:
        res_sc["menit"] = np.floor((res_sc[res_ts_col] - t_start) / 60).astype(int) + 1
        res_sc = res_sc[res_sc["menit"].between(1, 10)]
        cpu_per_min = res_sc.groupby("menit")[cpu_col].mean().reindex(range(1, 11))

        plt.figure(figsize=(8, 4))
        plt.plot(cpu_per_min.index, cpu_per_min.values, marker="^", color="#2ca02c", linewidth=2)
        plt.title(f"Rerata Penggunaan CPU Conversion Server per Menit ({sc['name']})")
        plt.xlabel("Menit ke-")
        plt.ylabel("Penggunaan CPU (%)")
        plt.xticks(range(1, 11))
        plt.grid(True, linestyle="--", alpha=0.6)
        plt.tight_layout()
        plt.savefig(os.path.join(PLOTS_DIR, f"grafik_cpu_{sc['name']}.png"), dpi=200)
        plt.close()

summary_df = pd.DataFrame(summary_rows)
summary_csv_path = os.path.join(RESULTS_DIR, "ringkasan_metrik.csv")
summary_df.to_csv(summary_csv_path, index=False)

with open(os.path.join(RESULTS_DIR, "daftar_id_hilang.txt"), "w") as f:
    for sc_name, ids in missing_ids_report.items():
        f.write(f"=== {sc_name} (Total Hilang: {len(ids)}) ===\n")
        f.write(", ".join(ids[:100]) + (" ... [terpotong]" if len(ids) > 100 else "") + "\n\n")

print("\n=== RINGKASAN HASIL EKSPERIMEN ===")
print(summary_df.to_string(index=False))
print(f"\nCSV ringkasan disimpan di : {summary_csv_path}")
print(f"Semua grafik PNG disimpan : {PLOTS_DIR}/")