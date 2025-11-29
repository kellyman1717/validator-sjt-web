import streamlit as st
import pandas as pd
import pdfplumber
import re
import io
import xlsxwriter

# --- CONFIGURASI HALAMAN ---
st.set_page_config(page_title="Validator SJT Web", layout="wide")

st.title("📑 Validator Jawaban Peserta SJT (Web Version)")
st.markdown("""
Aplikasi ini memvalidasi jawaban peserta dari file PDF menggunakan Scoring Matriks.
""")

# --- SIDEBAR: UPLOAD MATRIKS ---
st.sidebar.header("1. Upload Matriks Penilaian")
file_matriks = st.sidebar.file_uploader("Upload file Matriks (CSV)", type=["csv"])

# --- FUNGSI LOAD MATRIKS ---
def load_matrix(uploaded_file):
    try:
        df = pd.read_csv(uploaded_file, index_col=0)
        # Cleaning index & columns (Upper & Strip) agar cocok dengan logika asli
        df.index = df.index.str.strip().str.upper()
        df.columns = df.columns.str.strip().str.upper()
        return df
    except Exception as e:
        st.error(f"Gagal membaca matriks: {e}")
        return None

# --- FUNGSI EKSTRAKSI (Diadaptasi dari validator_sjt.py) ---
def extract_data_and_validate(pdf_file, df_matrix):
    hasil_validasi = {
        'total_pdf': 0,
        'total_hitung': 0,
        'jumlah_soal': 0,
        'notes': [],
        'is_valid': True
    }
    
    try:
        # pdfplumber bisa membaca file object langsung dari Streamlit uploader
        with pdfplumber.open(pdf_file) as pdf:
            full_text = ""
            for page in pdf.pages:
                text = page.extract_text()
                if text: full_text += text + "\n"
            
            # --- REGEX PATTERN (Sesuai kode asli Anda) ---
            # Group 1: Jawaban Peserta, Group 2: Kunci PDF, Group 3: Skor PDF
            pattern = re.compile(r"\b([A-D]{4})\s+([A-D]{4})\s+([0-9]+[.,]?[0-9]*)")
            
            matches = pattern.findall(full_text)
            hasil_validasi['jumlah_soal'] = len(matches)
            
            for idx, match in enumerate(matches):
                jawaban_peserta = match[0].upper()
                kunci_pdf = match[1].upper()
                
                # Bersihkan format skor
                skor_str = match[2].replace(',', '.')
                if skor_str.endswith('.'): skor_str = skor_str[:-1]
                skor_pdf = float(skor_str)
                
                # Logika Lookup Matriks
                try:
                    skor_seharusnya = float(df_matrix.at[kunci_pdf, jawaban_peserta])
                    
                    hasil_validasi['total_pdf'] += skor_pdf
                    hasil_validasi['total_hitung'] += skor_seharusnya
                    
                    # Cek selisih (Toleransi floating point)
                    if abs(skor_pdf - skor_seharusnya) > 0.01:
                        hasil_validasi['is_valid'] = False
                        hasil_validasi['notes'].append(
                            f"Soal {idx+1}: Kunci={kunci_pdf}, Jawab={jawaban_peserta} -> PDF={skor_pdf}, Matriks={skor_seharusnya}"
                        )
                except KeyError:
                    hasil_validasi['notes'].append(f"Kombinasi {kunci_pdf}-{jawaban_peserta} tidak ada di Matriks")
                    hasil_validasi['total_pdf'] += skor_pdf
                    hasil_validasi['is_valid'] = False

    except Exception as e:
        hasil_validasi['is_valid'] = False
        hasil_validasi['notes'].append(f"Error pembacaan PDF: {str(e)}")
        
    return hasil_validasi

# --- LOGIKA UTAMA ---
if file_matriks is not None:
    df_matrix = load_matrix(file_matriks)
    
    if df_matrix is not None:
        st.success("✅ Matriks berhasil dimuat!")
        
        # Tampilkan preview matriks (opsional)
        with st.expander("Lihat Preview Matriks"):
            st.dataframe(df_matrix.head())

        st.header("2. Upload PDF Peserta")
        uploaded_pdfs = st.file_uploader("Upload File PDF Peserta (Bisa Banyak Sekaligus)", type=["pdf"], accept_multiple_files=True)

        if uploaded_pdfs:
            if st.button("🚀 Proses Validasi"):
                laporan_akhir = []
                progress_bar = st.progress(0)
                
                for i, pdf_file in enumerate(uploaded_pdfs):
                    # Proses setiap file
                    result = extract_data_and_validate(pdf_file, df_matrix)
                    
                    # Tentukan status teks
                    if result['jumlah_soal'] == 0:
                        status_text = "ERROR (Pola Tidak Ditemukan)"
                        ket = "Format teks PDF mungkin berbeda"
                    elif result['is_valid']:
                        status_text = "VALID"
                        ket = "Sesuai Matriks"
                    else:
                        status_text = "INVALID"
                        ket = "; ".join(result['notes'])
                    
                    laporan_akhir.append({
                        'Nama File': pdf_file.name,
                        'Status': status_text,
                        'Jumlah Soal': result['jumlah_soal'],
                        'Total Skor PDF': round(result['total_pdf'], 2),
                        'Total Skor Validasi': round(result['total_hitung'], 2),
                        'Selisih': round(result['total_pdf'] - result['total_hitung'], 2),
                        'Keterangan': ket
                    })
                    
                    # Update progress bar
                    progress_bar.progress((i + 1) / len(uploaded_pdfs))

                # --- HASIL AKHIR ---
                st.success("Proses Selesai!")
                df_report = pd.DataFrame(laporan_akhir)
                
                # Tampilkan Tabel di Web
                st.dataframe(df_report)

                # --- DOWNLOAD BUTTON ---
                # Membuat file Excel di memori (buffer) agar bisa didownload
                buffer = io.BytesIO()
                with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                    df_report.to_excel(writer, index=False, sheet_name='Hasil Validasi')
                
                st.download_button(
                    label="📥 Download Laporan Excel",
                    data=buffer.getvalue(),
                    file_name="Hasil_Validasi_Lengkap.xlsx",
                    mime="application/vnd.ms-excel"
                )
else:
    st.info("👈 Silakan upload file Matriks Penilaian.csv di sidebar sebelah kiri untuk memulai.")