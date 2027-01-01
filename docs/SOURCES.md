# Corpus sources

All files below are public pages or PDFs from Thapar Institute (`thapar.edu` and official student-life pages). Retrieved on **2027-01-01**. No student records or personal data are stored.

The corpus is listed in `config/corpus.thapar.yaml`. To point Citebook at another university, copy that file, change the source list, and set `CORPUS_CONFIG`.

Older copies are kept on purpose. The assistant prefers documents marked `current` and flags a citation as stale when the document is `superseded` or older than `STALE_AFTER_DAYS` (default 1095 days).

| id | title | published | status | url |
| --- | --- | --- | --- | --- |
| academic-regulations-2026 | Academic Regulations (updated March 2026) | 2026-03-01 | current | https://www.thapar.edu/images/pdf/AcademicRegulations.pdf |
| academic-regulations-2022 | Academic Regulations (updated November 2022) | 2022-11-01 | superseded | https://www.thapar.edu/images/pdf/academic_regulations_june2022.pdf |
| academic-regulations-2019 | Academic Regulations (updated January 2019) | 2019-01-01 | superseded | https://updated.thapar.edu/images/pdf/academic_regulations_january2019.pdf |
| hostel-timings | Hostel Timings | 2026-01-01 | current | https://www.thapar.edu/upload/files/Hostel%20Timings.pdf |
| hostel-facilities | Hostel and Other Facilities (prospectus extract) | 2024-01-01 | current | https://www.thapar.edu/upload/files/30_HOSTEL_FACILITIES.pdf |
| hostel-facilities-2016 | Hostel and Other Facilities (2016 prospectus extract) | 2016-01-01 | superseded | https://www.thapar.edu/images/admission2016/Hostel%20Facilities.pdf |
| code-of-conduct | Code of Conduct Policy | 2023-01-01 | current | https://www.thapar.edu/webroot/upload/files/CODE%20OF%20CONDUCT%20POLICY.pdf |
| anti-ragging-policy | Anti Ragging Policy | 2023-01-01 | current | https://www.thapar.edu/webroot/upload/files/Anti-Ragging%20Policy.pdf |
| hostel-retention-even-2026-27 | Hostel Retention and Fee Payment, Even Semester 2026-27 | 2026-11-12 | current | https://updated.thapar.edu/upload/files/TIET-Hostel%20Retention%20Notice%20(EVEN%202026-27).pdf |
| hostel-refund-2023-24 | Hostel Fee Refund Policy 2023-2024 | 2023-04-01 | superseded | https://updated.thapar.edu/upload/files/Hostel%20Refund%20Policyupdated.pdf |
| admissions-refund-2023-24 | Admissions 2023-2024 Refund Policy | 2023-04-18 | superseded | https://admission.thapar.edu/downloads/643e357e1ed03661950104_Admissions20232024RefundPolicy.pdf |
| admissions-refund-2025-26 | Admissions 2025-2026 Refund Policy | 2025-06-27 | current | https://ik.imagekit.io/itmh/Guest%20Room%20Website/Student%20Circulars/Admissions%202025-2026%20Refund%20Policy.pdf |
| hostel-fee-structure-2026-27 | Hostel Fee Structure, Odd Semester 2026-27 | 2026-07-01 | current | https://ik.imagekit.io/itmh/Guest%20Room%20Website/Student%20Circulars/Fee%20Structure%20Odd%20Sem%20July%20to%20Dec%20(2026-27).pdf |
| admissions-faq | Frequently Asked Questions (admissions prospectus extract) | 2018-01-01 | superseded | https://www.thapar.edu/upload/files/34_FREQUENTLY_ASKED_QUESTIONS_%28FAQ%29.pdf |
| cilp-brief | Brief Introduction (includes CILP activities) | 2017-01-01 | superseded | https://www.thapar.edu/upload/files/03_BRIEF_INTRODUCTION(1).pdf |
| cilp-introduction-page | CILP Introduction (official placements page) | 2023-07-15 | current | https://thapar.edu/academics/centers/introduction5 |
| campusconnect-refund-guide | Hostel refund policy guide (Campus Connect) | 2026-11-12 | current | https://campusconnect.thapar.edu/hostels/hostel/refund |
| campusconnect-living-guide | Living in residence guide (Campus Connect) | 2026-11-12 | current | https://campusconnect.thapar.edu/hostels/hostel/living |
| disciplinary-page | Disciplinary rules (official student page) | 2026-01-01 | current | https://www.thapar.edu/students/pages/disciplinary |

## Notes

- No standalone public placement-policy PDF with a one-offer rule was found. Placement questions that need such a rule are labeled unanswerable.
- The admissions FAQ and 2016/2017 extracts are old. They stay in the index so eval can test stale and conflicting clauses.
- The disciplinary HTML page names public office-holders. Citebook stores the page text only; it does not collect user identity.
- Local copies live under `data/raw/`. `scripts/fetch_corpus.py` re-downloads a file if it is missing.
