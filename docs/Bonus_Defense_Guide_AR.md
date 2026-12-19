# دليل مناقشة البونص السريع — CSAI 203 (أسامة · إيمان · روضة)

> **الهدف:** أي حد في التيم يقدر يجاوب على أي سؤال من الـ TA في البونص في **30 ثانية** بثقة ومن غير تعقيد.
> **إجمالي البونص المنفّذ:** **+4.0 / 5.0 درجات** (Bonus 1A + 1B + 1C + 1D + Bonus 3).

---

## 1. ملخص البونص في سطر واحد لكل بند

| البند | الدرجة | البرانش | الملفات الأساسية | إجابة سريعة للـ TA |
|---|---:|---|---|---|
| **1A — Flask Blueprints** | 0.5 | `bonus/app-factory-and-patterns` | `src/app/controllers/__init__.py` + 11 Blueprints | قسّمنا كل الـ routes لـ 11 Blueprints حسب المجال (Auth, Courses, Quizzes, Attempts, Review, Admin...) بدل ملف `app.py` واحد ضخم، وبتتسجل ديناميكياً في `register_controllers(app)`. |
| **1B — App Factory (`create_app`)** | 1.0 | `bonus/app-factory-and-patterns` | `src/app/__init__.py`, `src/app/config.py`, `run.py` | بدل ما نعمل `app = Flask(__name__)` كـ global variable، بننشئه جوا `create_app(config_name)` مع 3 بروفايلات منفصلة (`DevelopmentConfig`, `TestingConfig`, `ProductionConfig`)، وده بيسمح لكل test يعمل instance معزولة بـ in-memory SQLite. |
| **1C — Repository Pattern** | 1.0 | `bonus/repository-pattern` | `src/app/repositories/` (`BaseRepository` + 9 Repositories) | فصلنا استعلامات SQLAlchemy عن الـ Controllers في طبقة `repositories/`، فلو غيرنا طريقة التخزين أو الـ DB نعدل في الـ Repository بس والـ Controllers والـ HTTP routes تفضل زي ما هي. |
| **1D — Design Patterns (Singleton + Adapter + Strategy)** | 0.5 | `bonus/app-factory-and-patterns` | `src/app/utils/clock.py`, `src/app/adapters/export_adapter.py`, `src/app/strategies/grading_strategy.py` | طبّقنا **3 Patterns** (المطلوب 2 على الأقل): **Strategy** لتصحيح أنواع الأسئلة، **Singleton** لساعة السيرفر (`ServerClock`)، و **Adapter** لتصدير الدرجات (`CsvGradeExportAdapter` و `JsonGradeExportAdapter`). |
| **3 — `app.test_client()` & Coverage ≥ 80% في CI** | 1.0 | `bonus/coverage-ci` | `.github/workflows/ci.yml`, `tests/test_bonus_*.py`, `requirements.txt` | شغّلنا `pytest-cov` جوا GitHub Actions مع شرط `--cov-fail-under=80` على الـ controllers والـ repositories، ومعاه tests كاملة بـ `app.test_client()` بتجرّب الـ HTTP lifecycle كامل. |

---

## 2. أهم أسئلة الـ TA المتوقعة + إجاباتها الجاهزة

### س1: ليه استخدمتوا Application Factory (`create_app(config_name)`)؟ وإيه الـ Trade-off بتاعه؟
- **السبب:**
  1. منع الـ global state coupling (لو `app` global، الـ tests هتتداخل مع بعض وتبوظ الداتابيز).
  2. دعم بيئات مختلفة بنظافة: `create_app("development")` و `create_app("testing")` (بـ `sqlite:///:memory:` و `CSRF_ENABLED=False`) و `create_app("production")`.
  3. تهيئة الـ extensions (`db.init_app(app)`, `server_session.init_app(app)`) بدون circular imports.
- **الـ Trade-off:** بيزوّد سطرين boilerplate في البداية (لازم `app.app_context()` لما نستخدم `db` برا الـ requests) لكنه أسهل بكتير في الـ Testing والـ Deployment.

### س2: ليه استخدمتوا Repository Pattern؟ وإيه الفرق بينه وبين الـ Model؟
- **الفرق:** الـ **Model** (`src/app/models/`) بيمثّل شكل الجداول والعلاقات وقواعد الـ entity، أما الـ **Repository** (`src/app/repositories/`) فبيمثّل **طبقة الاستعلامات** (`get_by_id`, `list_by_instructor`, `finalize_atomic`...).
- **الفائدة:** الـ Controllers بقت أقرأ وأقصر ومفصولة عن تفاصيل SQLAlchemy، وكمان نقدر نعمل Unit Test للـ Controllers بـ Mock Repository بسهولة.
- **الـ Trade-off:** عدد ملفات وكلاسات أكتر شوية، لكنه بيمنع تكرار نفس الـ queries في أكتر من Controller.

### س3: اشرحولي الـ 3 Design Patterns في Bonus 1D (واحد واحد في جملتين)
1. **Strategy Pattern (`src/app/strategies/grading_strategy.py`):**
   - عندنا واجهة `GradingStrategy` وليها 3 تنفيذات: `SingleChoiceStrategy`, `MultipleSelectStrategy`, `TrueFalseStrategy`.
   - `GradingController` بينادي `get_grading_strategy(question.type).grade(...)` بدون `if/elif` ضخمة، ولو ضفنا نوع سؤال جديد بنضيف كلاس جديد بس (Open/Closed Principle).
2. **Singleton Pattern (`src/app/utils/clock.py` — `ServerClock`):**
   - Thread-safe Singleton (باستخدام `threading.Lock` و `__new__`) بيضمن إن السيستم كله بيقرأ الوقت من **مصدر واحد بس** (SRS Assumption A-5) عشان الـ Timer والـ Session Timeout والـ Auto-Submit ميكونش بينهم أي فرق توقيت، وفيه `freeze()` و `reset()` عشان الـ tests.
3. **Adapter Pattern (`src/app/adapters/export_adapter.py` — `GradeExportAdapter`):**
   - بيلف مكتبة Python الـ `csv` (`CsvGradeExportAdapter`) ومكتبة `json` (`JsonGradeExportAdapter`) ورا واجهة موحدة `export(headers, rows, base_filename) -> ExportPayload`.
   - `InstructorReviewController` بينادي `get_export_adapter(fmt).export(...)` من غير ما يعرف تفاصيل `csv.writer` أو `StringIO`، فلو عايزين نصدّر Excel أو PDF مستقبلاً نضيف Adapter جديد بس.

### س4: إزاي بتثبتوا إن الـ Coverage ≥ 80% في GitHub Actions؟
- في `.github/workflows/ci.yml` بنشغّل:
  `python -m pytest --cov=src/app/controllers --cov=src/app/repositories --cov-report=term-missing --cov-fail-under=80`
- لو الـ coverage نزل عن 80%، الـ CI job بيفشل أوتوماتيك (Red Build) قبل حتى ما يوصل لخطوة بناء الـ Docker image.

### س5: ليه سبتوا برانشات `bonus/` وممسحتوهاش بعد الـ Merge؟
- التزاماً بقاعدة الـ **Branch Retention Policy** في المشروع، عشان الـ TA يقدر يراجع تاريخ الـ commits والـ PRs ويميز بوضوح بين شغل Phase 5 الأساسي وشغل كل جزء في البونص:
  - `bonus/app-factory-and-patterns`
  - `bonus/repository-pattern`
  - `bonus/coverage-ci`
