import os
import json

# Mengimpor semua parser yang diperlukan.
# Asumsi: Setiap folder parser memiliki file `parser.py` dengan kelas `Parser`.
# Atau, Anda bisa menggunakan `dispatcher.py` jika itu yang akan mengendalikan logika.
from bpmn_mp.parsers.dispatcher import dispatch_parse

ALLOWED_EXTENSIONS = {'.bpmn', '.xpdl', '.xml', '.bpm'}

def get_file_extension(file_path):
    """
    Mendapatkan ekstensi file dari path file.

    Args:
        file_path (str): Path ke file.

    Returns:
        str: Ekstensi file dalam huruf kecil, atau string kosong jika tidak ada.
    """
    _, file_extension = os.path.splitext(file_path)
    return file_extension.lower()

def parse_extension(file_path):
    """
    Antarmuka utama untuk mengurai file berdasarkan ekstensinya.
    Ini adalah fungsi yang akan dipanggil oleh pengguna library.

    Args:
        file_path (str): Path ke file yang akan diurai.

    Returns:
        dict: Data yang diurai dalam format JSON.

    Raises:
        FileNotFoundError: Jika file tidak ditemukan.
        ValueError: Jika ekstensi file tidak didukung.
        Exception: Jika ada kesalahan lain selama parsing.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File tidak ditemukan: {file_path}")

    file_ext = get_file_extension(file_path)
    if file_ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Ekstensi file tidak didukung: {file_ext}")

    try:
        # Panggil fungsi dispatch_parse dari dispatcher.py
        # Fungsi ini akan menentukan parser mana yang akan digunakan berdasarkan ekstensi file.
        parsed_data, _ = dispatch_parse(file_path)
        return parsed_data
    except Exception as e:
        # Tangani kesalahan parsing dan berikan pesan yang jelas.
        raise Exception(f"Gagal mengurai file {file_path}: {e}")

# src/bpmn_mp/parsers/dispatcher.py

import os

# Asumsi: Setiap folder parser memiliki file `detector.py` dan `parser.py`.
# Impor kelas-kelas detektor dan parser dari setiap modul.
from bpmn_mp.parsers.xml_parser.parser import Parser as XMLParser
from bpmn_mp.parsers.xpdl_parser.parser import Parser as XPDLParser
from bpmn_mp.parsers.bpmn_parser.parser import Parser as BPMNParser
from bpmn_mp.parsers.native_parser.parser import Parser as NativeParser

# Dictionary untuk memetakan ekstensi ke kelas parser.
PARSERS_MAP = {
    '.xml': (XMLParser, 'xml_parser'),
    '.xpdl': (XPDLParser, 'xpdl_parser'),
    '.bpmn': (BPMNParser, 'bpmn_parser'),
    '.bpm': (NativeParser, 'native_parser')
}

def dispatch_parse(file_path):
    """
    Mendistribusikan permintaan parsing ke parser yang sesuai
    berdasarkan ekstensi file.

    Args:
        file_path (str): Path ke file yang akan diurai.

    Returns:
        tuple: (data yang diurai, nama format)
    
    Raises:
        ValueError: Jika tidak ada parser yang cocok untuk ekstensi file.
    """
    _, file_ext = os.path.splitext(file_path)
    file_ext = file_ext.lower()

    if file_ext not in PARSERS_MAP:
        raise ValueError(f"Tidak ada parser yang cocok untuk ekstensi file: {file_ext}")
    
    parser_class, format_name = PARSERS_MAP[file_ext]
    parser_instance = parser_class()
    parsed_data = parser_instance.parse_file(file_path)
    
    return parsed_data, format_name

# src/bpmn_mp/parsers/xml_parser/parser.py

class Parser:
    """
    Contoh kelas parser untuk file XML.
    Fungsi ini harus diimplementasikan untuk setiap jenis parser.
    """
    def parse_file(self, file_path):
        # Logika parsing file XML Anda di sini.
        # Untuk demonstrasi, kita akan mengembalikan data dummy.
        print(f"Mengurai file XML: {file_path}")
        with open(file_path, 'r') as f:
             # Baca data file, misalnya
             pass
        return {"type": "xml", "data": "dummy_data_dari_xml"}

# src/bpmn_mp/parsers/xpdl_parser/parser.py

class Parser:
    """
    Contoh kelas parser untuk file XPDL.
    """
    def parse_file(self, file_path):
        # Logika parsing file XPDL Anda di sini.
        print(f"Mengurai file XPDL: {file_path}")
        return {"type": "xpdl", "data": "dummy_data_dari_xpdl"}

# src/bpmn_mp/parsers/bpmn_parser/parser.py

class Parser:
    """
    Contoh kelas parser untuk file BPMN.
    """
    def parse_file(self, file_path):
        # Logika parsing file BPMN Anda di sini.
        print(f"Mengurai file BPMN: {file_path}")
        return {"type": "bpmn", "data": "dummy_data_dari_bpmn"}

# src/bpmn_mp/parsers/native_parser/parser.py

class Parser:
    """
    Contoh kelas parser untuk file Native (.bpm).
    """
    def parse_file(self, file_path):
        # Logika parsing file Native Anda di sini.
        print(f"Mengurai file Native: {file_path}")
        return {"type": "native", "data": "dummy_data_dari_native"}