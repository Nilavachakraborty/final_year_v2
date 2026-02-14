import os
import glob
import re
import pandas as pd

from rag_utils import row_to_doc, embed_texts, build_faiss_index, save_index

DATA_DIR = "data"


def safe_get(row, keys):
    """
    Try multiple possible column names and return the first value that exists.
    Used for year / department / company metadata.
    """
    for k in keys:
        if k in row:
            return row[k]
    return None


def extract_year_from_filename(filename: str):
    """
    Extract a 4-digit year from a file name like 'placement_2024.csv'.
    Works for 2023, 2024, 2025, etc.
    """
    m = re.search(r"(20\d{2})", filename)
    return m.group(1) if m else None


def main():
    print("=== Building RAG index for placements (multi-CSV with year) ===")

    csv_paths = glob.glob(os.path.join(DATA_DIR, "*.csv"))
    if not csv_paths:
        print(f"ERROR: No CSV files found in {DATA_DIR}/")
        return

    print("Found CSV files:")
    for p in csv_paths:
        print("  -", os.path.basename(p))

    docs = []
    texts = []
    doc_id = 0

    for path in csv_paths:
        filename = os.path.basename(path)
        table_name = os.path.splitext(filename)[0]              # e.g. placement_2024
        year_from_name = extract_year_from_filename(filename)   # e.g. "2024" or None

        df = pd.read_csv(path)
        print(f"\nReading {path} (table = {table_name}, year_from_name = {year_from_name})")
        print("Columns:", list(df.columns))

        for _, row in df.iterrows():
            # 1) Try to get year from a column first
            year_from_row = safe_get(
                row,
                ["year", "Year", "YEAR", "Academic Year", "Batch"]
            )

            # 2) If not present, fall back to filename (2023/2024/2025…)
            year_used = str(year_from_row) if pd.notna(year_from_row) else year_from_name

            base_text = row_to_doc(row)

            # 3) Ensure the text *always* contains "Year: XXXX" when we know it
            if year_used:
                text = f"Year: {year_used}\n{base_text}"
            else:
                text = base_text

            texts.append(text)

            docs.append({
                "id": doc_id,
                "text": text,
                "table": table_name,

                # year used in the small "Sources" box
                "year": year_used,

                # department & company if such columns exist
                "department": safe_get(
                    row,
                    ["department", "Department", "Dept", "Branch", "BRANCH", "Programme"]
                ),
                "company": safe_get(
                    row,
                    ["company", "Company", "Company Name", "COMPANY", "Recruiter"]
                ),
            })
            doc_id += 1

    print(f"\nTotal documents (rows) indexed: {len(texts)}")

    print("Creating embeddings with Gemini…")
    vectors = embed_texts(texts)
    print(f"Embeddings shape: {vectors.shape}")

    print("Building FAISS index…")
    index = build_faiss_index(vectors)

    print("Saving index and docs…")
    save_index(index, docs, index_dir="index")

    print("✅ Index built successfully! Files saved in ./index")


if __name__ == "__main__":
    main()
