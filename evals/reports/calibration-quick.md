# Calibration (quick, n=10000 per seed)

| role | seed 1 (cond.) | seed 2 (cond.) | seed 3 (cond.) |
| --- | --- | --- | --- |
| agent_dev | 4.55% | 4.18% | 4.38% |
| llm_algo | 2.04% | 1.94% | 2.15% |
| ai_infra | 3.55% | 3.08% | 3.58% |
| rec_algo | 5.88% | 6.27% | 5.51% |
| backend | 4.72% | 5.10% | 4.37% |
| frontend | 4.00% | 4.23% | 3.88% |
| systems | 2.69% | 2.67% | 2.83% |
| qa_sre | 4.01% | 3.98% | 3.77% |
| data_dev | 6.05% | 6.30% | 5.96% |
| security | 9.34% | 9.48% | 9.71% |
| gamedev | 9.32% | 9.40% | 9.29% |
| quant_dev | 3.62% | 3.93% | 3.78% |
| ai_pm | 3.14% | 3.37% | 3.08% |
| pm | 4.02% | 3.65% | 3.97% |
| solution_arch | 3.64% | 3.67% | 3.95% |
| soe_tech | 6.25% | 6.28% | 6.33% |
| bank_tech | 8.05% | 7.20% | 7.51% |
| civil_service | 5.25% | 5.29% | 4.81% |
| phd | 4.38% | 5.08% | 4.68% |
| research_assistant | 7.83% | 7.11% | 8.61% |
| industry_researcher | 1.92% | 2.13% | 2.18% |
| faculty_postdoc | 3.92% | 4.03% | 4.23% |

Average follow-ups per session: seed 1: 0.63, seed 2: 0.64, seed 3: 0.62
Requirement: every role within [1.5%, 10.0%] among eligible sessions -> PASS
