"""Örnek dizi kütüphanesi (US-10).

Proteinler UniProt, DNA dizileri NCBI RefSeq kayıtlarından alınmıştır.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from seqlab.db.models import SampleSequence

SAMPLE_SEQUENCES: tuple[dict[str, str], ...] = (
    {
        "name": "İnsan hemoglobin alfa",
        "accession": "P69905",
        "organism": "Homo sapiens",
        "sequence_type": "protein",
        "residues": (
            "MVLSPADKTNVKAAWGKVGAHAGEYGAEALERMFLSFPTTKTYFPHFDLSHGSAQVKGHGKKVADALTNAVAHV"
            "DDMPNALSALSDLHAHKLRVDPVNFKLLSHCLLVTLAAHLPAEFTPAVHASLDKFLASVSTVLTSKYR"
        ),
        "description": "Hemoglobin alfa alt birimi, tam uzunluk (142 aa)",
    },
    {
        "name": "Fare hemoglobin alfa",
        "accession": "P01942",
        "organism": "Mus musculus",
        "sequence_type": "protein",
        "residues": (
            "MVLSGEDKSNIKAAWGKIGGHGAEYGAEALERMFASFPTTKTYFPHFDVSHGSAQVKGHGKKVADALASAAGHL"
            "DDLPGALSALSDLHAHKLRVDPVNFKLLSHCLLVTLASHHPADFTPAVHASLDKFLASVSTVLTSKYR"
        ),
        "description": "Hemoglobin alfa alt birimi, tam uzunluk (142 aa)",
    },
    {
        "name": "İnsan p53 (N-ucu)",
        "accession": "P04637",
        "organism": "Homo sapiens",
        "sequence_type": "protein",
        "residues": (
            "MEEPQSDPSVEPPLSQETFSDLWKLLPENNVLSPLPSQAMDDLMLSPDDIEQWFTEDPGPDEAPRMPEAAPPVA"
            "PAPAAPTPAAPAPAPSWPLSSSVPSQ"
        ),
        "description": "Tümör baskılayıcı p53, 1-100. kalıntılar",
    },
    {
        "name": "Fare p53 (N-ucu)",
        "accession": "P02340",
        "organism": "Mus musculus",
        "sequence_type": "protein",
        "residues": (
            "MTAMEESQSDISLELPLSQETFSGLWKLLPPEDILPSPHCMDDLLLPQDVEEFFEGPSEALRVSGAPAAQDPVT"
            "ETPGPVAPAPATPWPLSSFVPSQKTY"
        ),
        "description": "Tümör baskılayıcı p53, 1-100. kalıntılar",
    },
    {
        "name": "İnsan HBB kodlayan DNA",
        "accession": "NM_000518.5",
        "organism": "Homo sapiens",
        "sequence_type": "dna",
        "residues": (
            "ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCCGTTACTGCCCTGTGGGGCAAGGTGAACGTGGATGAAGTTGG"
            "TGGTGAGGCCCTGGGCAGGCTGCTGGTGGTCTACCCTTGGACCCAGAGGTTCTTTGAGTCCTTTGGGGATCTGT"
            "CCACTCCTGATGCTGTTATGGGCAACCCTAAGGTGAAGGCTCATGGCAAGAAAGTGCTCGGTGCCTTTAGTGAT"
            "GGCCTGGCTCACCTGGACAACCTCAAGGGCACCTTTGCCACACTGAGTGAGCTGCACTGTGACAAGCTGCACGT"
            "GGAT"
        ),
        "description": "Hemoglobin beta kodlayan dizisinin ilk 300 nükleotidi",
    },
    {
        "name": "Fare Hbb-bt kodlayan DNA",
        "accession": "NM_008220.5",
        "organism": "Mus musculus",
        "sequence_type": "dna",
        "residues": (
            "ATGGTGCACCTGACTGATGCTGAGAAGGCTGCTGTCTCTGGCCTGTGGGGAAAGGTGAACGCCGATGAAGTTGG"
            "TGGTGAGGCCCTGGGCAGGCTGCTGGTTGTCTACCCTTGGACCCAGCGGTACTTTGATAGCTTTGGAGACCTAT"
            "CCTCTGCCTCTGCTATCATGGGTAATGCCAAAGTGAAGGCCCATGGCAAGAAAGTGATAACTGCCTTTAACGAT"
            "GGCCTGAATCACTTGGACAGCCTCAAGGGCACCTTTGCCAGCCTCAGTGAGCTCCACTGTGACAAGCTGCATGT"
            "GGAT"
        ),
        "description": "Hemoglobin beta (t zinciri) kodlayan dizisinin ilk 300 nükleotidi",
    },
)


def seed_sample_sequences(db: Session) -> int:
    """Eksik örnek dizileri ekler; tekrar çağrıldığında kayıt çoğaltmaz.

    Args:
        db: Veritabanı oturumu.

    Returns:
        Eklenen kayıt sayısı.
    """
    existing = set(db.scalars(select(SampleSequence.name)))
    missing = [SampleSequence(**data) for data in SAMPLE_SEQUENCES if data["name"] not in existing]
    db.add_all(missing)
    db.commit()
    return len(missing)
