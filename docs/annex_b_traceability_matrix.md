# Implemented control traceability

| Control | Regulatory context | Implementation evidence |
|---|---|---|
| Transactional UTC audit events, attributed changes and tamper detection | Electronic audit trails under 21 CFR 11.10(e) | `gxp.audit`, rollback and tamper tests |
| Historical revision windows and resolvable clause provenance | ALCOA+ accuracy and contemporaneity | `gxp.retrieval.allowed`, effective-date boundary tests |
| Named reviewer, recorded signature meaning and human decision | Human oversight in the draft Annex 22 scope discussion and the quality-unit review remedy in the Purolea letter | `gxp.review.sign`, database acceptance trigger |
| Pinned local artifacts, hashes and versioned registries | Annex 11 supplier oversight and GAMP change-control context | `gxp.registry`, SBOM, staged update procedure |
| Evidence thresholds and persisted abstention | Risk-based credibility evaluation within a stated context of use | `gxp.investigate`, evaluation report |

The table identifies design relationships. Site qualification, record retention and supplier assessment require additional evidence. The FDA letter addresses one recipient's circumstances. [Electronic records controls](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-11/subpart-B/section-11.10) · [European Commission consultation and draft Annex 22](https://health.ec.europa.eu/consultations/stakeholders-consultation-eudralex-volume-4-good-manufacturing-practice-guidelines-chapter-4-annex_en) · [FDA letter of April 2, 2026](https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters/purolea-cosmetics-lab-722591-04022026)
