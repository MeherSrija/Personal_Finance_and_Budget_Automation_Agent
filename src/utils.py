import matplotlib.pyplot as plt
import os

def save_report_markdown(report_md: str, out_path: str):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report_md)

def make_plots_and_save(df, out_png: str):
    if 'date' not in df.columns:
        return
    df2 = df.copy()
    df2 = df2.set_index('date')
    monthly = df2['amount'].resample('M').sum()
    plt.figure(figsize=(6,3))
    monthly.plot(title="Monthly Spending")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    plt.savefig(out_png)
    plt.close()
