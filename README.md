# Online Quiz & Auto-Grading System

**Course:** CSAI 203 – Introduction to Software Engineering (Fall 2026)  
**Institution:** Zewail City of Science, Technology and Innovation – University of Science and Technology

## Team Members
| Name | University ID | Email |
| :--- | :--- | :--- |
| Osama Nabih | 202402487 | s-ossama.alkbsh@zewailcity.edu.eg |
| Rawda Kamal | 202402142 | s-rawda.kamal@zewailcity.edu.eg |
| Eman Mostafa | 202402330 | s-eman.taia@zewailcity.edu.eg |

## Project Overview
A monolithic MVC web application built with **Python (Flask)**, **SQLAlchemy**, **MySQL**, and **Jinja2** where:
- **Instructors** manage question banks, create/schedule/publish timed quizzes, authorize extra attempts, and control grade visibility.
- **Students** take quizzes in enrolled courses, have their answers autosaved and auto-graded, and view released grades.
- **Administrators** manage user accounts, roles, courses, and review the append-only audit log.

## Repository Structure
```text
.
├── docs/           # Project documentation (SRS & SDD)
│   ├── SRS_Phase2_Online_Quiz_System.pdf
│   └── SDD_Phase3_Online_Quiz_System.pdf
├── src/            # Application source code (Flask MVC)
├── tests/          # Unit and integration tests (pytest)
├── deployment/     # Deployment scripts and configuration
├── .gitignore
└── README.md
```

## Documentation
- **Phase 2 – Software Requirements Specification (SRS):** [`docs/SRS_Phase2_Online_Quiz_System.pdf`](docs/SRS_Phase2_Online_Quiz_System.pdf)
- **Phase 3 – Software Design Document (SDD):** [`docs/SDD_Phase3_Online_Quiz_System.pdf`](docs/SDD_Phase3_Online_Quiz_System.pdf)
