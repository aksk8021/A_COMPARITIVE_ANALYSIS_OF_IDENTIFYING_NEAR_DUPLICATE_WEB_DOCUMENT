# Near-Duplicate Web Document Detection

**GitHub repository name:** `near-duplicate-web-document-detection`

A research project comparing two approaches to identifying duplicate and near-duplicate web documents. The repository contains the NDD-1 and NDD-3 implementations, stemmed and unstemmed experiment variants, datasets, notebooks, historical outputs, and supporting local web-document utilities.

## Overview

The project implements and compares two research-based Near-Duplicate Detection (NDD) approaches:

- **NDD-1:** Based on *A Novel and Efficient Approach for Near Duplicate Page Detection in Web Crawling* (2009).
- **NDD-3:** Based on *A Near-Duplicate Detection Algorithm to Facilitate Document Clustering* (2014).

The experiments evaluate stemmed and unstemmed document representations to examine how text preprocessing affects near-duplicate detection. The primary objective is to identify documents containing substantially similar textual content, even when they are not completely identical.

This repository preserves research implementations and historical experiment artifacts. The current code should not be interpreted as a fully validated production system.

## Research objectives

The project explores the following:

1. Implement two different near-duplicate detection approaches.
2. Extract textual content from web documents.
3. Evaluate the effect of stemming and stop-word removal on document similarity.
4. Compare documents using their extracted textual representations.
5. Classify document pairs as unique, suspicious, or near-duplicates where the algorithm defines those categories.
6. Analyze experimental results using generated spreadsheets and statistical outputs.

## Algorithms

### 1. NDD-1

NDD-1 is based on:

*A Novel and Efficient Approach for Near Duplicate Page Detection in Web Crawling.*

The implementation extracts paragraph content from HTML documents and performs text preprocessing. The general workflow represented by the research scripts includes:

1. Fetching HTML content from a document URL.
2. Extracting text from paragraph (`<p>`) elements.
3. Removing punctuation and unnecessary whitespace.
4. Removing English stop words.
5. Calculating word frequencies.
6. Selecting the top 15 frequently occurring words.
7. Comparing selected words, their frequencies and their positions across document pairs.
8. Calculating similarity using the SDC, SDT and SSM components implemented in the research code.
9. Classifying document pairs using the configured SSM threshold.

The repository contains separate stemmed and unstemmed implementations:

- `near_duplicate_detection/ndd_1/src/ndd_01_stemmed.py`
- `near_duplicate_detection/ndd_1/src/ndd_01_unstemmed.py`
- `near_duplicate_detection/ndd_1/src/ndd_01.py`

The original notebooks are under `near_duplicate_detection/ndd_1/notebooks/`.

### 2. NDD-3

NDD-3 is based on:

*A Near-Duplicate Detection Algorithm to Facilitate Document Clustering.*

Unlike NDD-1, this implementation uses word representations based on hashing and compares the resulting document representations. The general workflow is:

1. Fetching HTML content from the supplied document URLs.
2. Extracting paragraph text.
3. Removing punctuation and stop words.
4. Applying Porter stemming in the stemmed implementation.
5. Generating hash values for processed words.
6. Comparing hash representations of document pairs.
7. Calculating a similarity percentage.
8. Classifying document pairs using the configured thresholds.

Relevant source files:

- `near_duplicate_detection/ndd_3/src/ndd_03_stemmed.py`
- `near_duplicate_detection/ndd_3/src/ndd_03_unstemmed.py`

The current implementation uses these classification boundaries:

| Similarity score | Existing classification |
|---|---|
| ≤ 60% | Unique |
| > 60% and < 80% | Suspicious |
| ≥ 80% | Near Duplicate (NDD) |

These thresholds reflect the existing implementation and should not be interpreted as universally applicable thresholds.

**Implementation caveat:** The current stemmed and unstemmed NDD-3 scripts need a preprocessing review. In particular, the unstemmed script still applies Porter stemming when generating its hash tokens, while the stemmed script stems tokens more than once. Treat the existing outputs as historical results until this is corrected and the experiments are rerun. A preprocessing correction must not change the scoring formula or classification thresholds.

### Experimental configurations

Both algorithms have stemmed and unstemmed variants:

| Algorithm | Configuration |
|---|---|
| NDD-1 | Stemmed |
| NDD-1 | Unstemmed |
| NDD-3 | Stemmed |
| NDD-3 | Unstemmed |

This enables comparison across algorithms and preprocessing configurations. The NDD-1 and NDD-3 datasets and results are maintained separately.

## Repository structure

The following is a high-level view of the maintained repository. Dataset and HTML template directories contain additional files that are not expanded here.

```text
.
├── near_duplicate_detection/
│   ├── ndd_1/
│   │   ├── data/
│   │   │   ├── datasets/
│   │   │   ├── historical/
│   │   │   └── legacy_root/
│   │   ├── notebooks/
│   │   ├── results/
│   │   │   ├── confusion_matrix/
│   │   │   └── summary/
│   │   ├── src/
│   │   ├── validation/
│   │   └── web_app/
│   │
│   └── ndd_3/
│       ├── data/datasets/
│       ├── notebooks/
│       ├── result/
│       ├── results/
│       │   ├── confusion_matrix/
│       │   └── summary/
│       └── src/
│
├── Localhost/
│   ├── app.py
│   ├── generate_url_dataset.py
│   ├── validate_document_dataset.py
│   ├── requirements.txt
│   ├── verification_of_datasets.ipynb
│   ├── tests/
│   └── templates/
│
├── archive/
│   ├── dataset_utilities/
│   └── legacy_dataset_tools/
├── graph/
│   └── graph.xlsx
├── Comparative_Analysis_of_Near_Duplicate_Web_Document_Detection.pdf
└── README.md
```

- `near_duplicate_detection/ndd_1/` and `near_duplicate_detection/ndd_3/` keep the two research implementations separate.
- `data/datasets/` contains the datasets used by the corresponding algorithm.
- `data/historical/` and `data/legacy_root/` retain earlier NDD-1 dataset copies and link lists.
- `notebooks/` contains the original interactive experiments.
- `results/summary/` contains historical summary outputs.
- `results/confusion_matrix/` contains the historical confusion-matrix scripts, notebooks and text outputs.
- NDD-3's `result/` directory contains generated pairwise Excel workbooks.
- `Localhost/` contains the local document server, URL workbook generator, exact-match validator, tests and HTML templates.
- `archive/` retains legacy dataset utilities and artifacts.
- `graph/graph.xlsx` is retained as a comparative-analysis artifact.

Generated Jupyter `.ipynb_checkpoints` directories are not part of the maintained notebook structure. Original experiment notebooks and historical result artifacts are retained.

## Datasets and experimental results

Datasets are stored separately under each algorithm's `data/datasets/` directory. Historical NDD-1 inputs are retained under `ndd_1/data/historical/`. Do not assume similarly named workbooks are interchangeable; historical and current files may contain different data.

The repository retains:

- Input Excel workbooks used in NDD-1 and NDD-3 experiments.
- Stemmed and unstemmed result summaries.
- Pairwise result workbooks generated by NDD-3.
- Historical confusion-matrix scripts, notebooks and text outputs.
- Research notebooks used during experimentation.
- The comparative graph workbook.

The confusion-matrix outputs should be treated as historical analysis pending validation of their ground-truth construction. A conventional confusion matrix requires independently established actual labels for the evaluated document pairs. Aggregate document counts or uniqueness percentages alone do not automatically provide pair-level ground truth. Do not interpret the existing metrics as validated without checking how the actual labels and counts were obtained.

## Technology stack

The project primarily uses Python and the following libraries and tools:

| Technology | Purpose |
|---|---|
| Python | Core research implementations and utilities |
| Flask | Local web server for serving HTML documents |
| Requests | Retrieving document content |
| BeautifulSoup | HTML parsing and text extraction |
| NLTK | Stop-word removal and Porter stemming |
| Pandas | Dataset processing and result analysis |
| NumPy | Numerical operations |
| xlwt / xlrd / openpyxl | Excel workbook input/output, depending on the script and file format |
| Jupyter Notebook | Interactive experimentation and validation |
| pytest | Tests for the maintained Localhost utilities |

## Execution

### Prerequisites

- Python installed.
- Dependencies for the script being run installed.
- NLTK English stop-word corpus available for the NDD scripts that use it.
- Experimental datasets available in the expected directory structure.
- Network access to the document URLs being processed, or the local document server running when using local URLs.

Install the Localhost utility dependencies from the repository root:

```bash
python -m pip install -r Localhost/requirements.txt
```

The research scripts may require additional dependencies depending on the selected implementation and notebook. The repository does not yet provide one consolidated dependency specification for every historical experiment. The NDD scripts use NLTK; download its English stop-word corpus if it is not already available:

```python
import nltk
nltk.download("stopwords")
```

### Step 1: Start the local document server

From the repository root:

```bash
cd Localhost
python app.py
```

The Flask application listens on:

```text
http://127.0.0.1:8000
```

The root endpoint serves `templates/root.html`. Numbered endpoints such as `/p1` and `/p802` serve their corresponding HTML templates. A page that does not exist returns HTTP 404.

Keep this server running while using local document URLs. Open a second terminal for the dataset generator, validator or research scripts.

### Step 2: Generate a local URL workbook

From the `Localhost/` directory in the second terminal:

```bash
python generate_url_dataset.py
```

This creates `local_document_urls.xls` in the current working directory. The workbook contains a `links` column with 802 local document URLs, from `http://127.0.0.1:8000/p1` through `http://127.0.0.1:8000/p802`.

### Step 3: Prepare or select a dataset

The research scripts expect an Excel workbook with a column named:

```text
links
```

Each row should contain a document URL accessible to the script. For example:

| links |
|---|
| http://127.0.0.1:8000/p1 |
| http://127.0.0.1:8000/p2 |
| http://127.0.0.1:8000/p3 |

Use the appropriate workbook from the relevant algorithm's `data/datasets/` directory. The original research scripts prompt for a dataset filename through standard input and may rely on a particular working directory. Check the input path expected by the selected script before running it; do not assume that a filename alone will resolve from the repository root.

### Step 4: Run an NDD implementation

For NDD-1, select one of the scripts in:

```text
near_duplicate_detection/ndd_1/src/
```

For NDD-3, select one of the scripts in:

```text
near_duplicate_detection/ndd_3/src/
```

The NDD-3 implementations are:

```text
ndd_03_stemmed.py
ndd_03_unstemmed.py
```

Run the selected script with Python from a working directory in which its expected dataset and output paths resolve. For example, after navigating to the appropriate source directory, run:

```bash
python ndd_03_stemmed.py
```

or:

```bash
python ndd_03_unstemmed.py
```

When prompted, provide the dataset filename expected by the script. NDD-1 can be run in the same way using its corresponding stemmed or unstemmed implementation. Because the original scripts use research-era relative paths and interactive input, exact commands can differ depending on the script and selected workbook.

## Localhost utilities

The `Localhost/` directory provides a Flask server for hosting the local HTML documents, a URL workbook generator, and a utility for checking exact matches in extracted paragraph text. These utilities are separate from the NDD-1 and NDD-3 scoring implementations.

### Generate URL dataset

`generate_url_dataset.py` creates an Excel workbook named `local_document_urls.xls` with a `links` column and 802 numbered local document URLs. Run it from the `Localhost/` directory.

### Validate exact document matches

With the Flask server running, execute from the `Localhost/` directory:

```bash
python validate_document_dataset.py local_document_urls.xls
```

The validator:

1. Reads the Excel workbook's `links` column.
2. Validates the supplied HTTP(S) URLs.
3. Fetches each document with a request timeout and checks the HTTP response.
4. Extracts text from paragraph elements.
5. Compares the first 400 words by exact token sequence.
6. Writes matching URL pairs to `res.txt`, replacing any previous report.

Optional settings are available:

```bash
python validate_document_dataset.py local_document_urls.xls --word-limit 400 --timeout 15 --output res.txt
```

The validator checks exact matches of the first N extracted words; it is not a replacement for either NDD algorithm. Invalid URLs, failed HTTP requests and documents with no extractable paragraph text are reported as errors rather than treated as matching empty documents.

### Run Localhost tests

From the repository root:

```bash
python -m pytest Localhost/tests
```

The tests cover the Flask root and numbered routes, missing-page responses, URL validation, empty document content, HTTP failures and exact pair comparison.

### Historical validation notebook

`Localhost/verification_of_datasets.ipynb` is retained as a historical research artifact. Its original implementation compares the first 2,000 words and has older request and output handling. It is not the maintained validator; use `validate_document_dataset.py` for the current workflow. The notebook has been kept unchanged to preserve the original experiment record.

NDD-1 also has its own validation utility and notebook under `near_duplicate_detection/ndd_1/validation/`. These should be considered separate from the maintained Localhost exact-match validator.

## Experimental results

The repository contains experimental outputs, including:

- Generated Excel spreadsheets containing document-pair comparisons.
- Text files containing aggregate classification results.
- Confusion-matrix calculations and associated outputs.
- Graph data used for comparative analysis.

These artifacts can be used to examine differences between NDD-1 and NDD-3 and the effects of stemmed and unstemmed preprocessing. They are retained as research history; their presence does not by itself establish that every metric has been independently validated.

## Reproducibility and limitations

The original research scripts contain assumptions that affect repeatability and execution:

- Some scripts request dataset filenames interactively.
- Some use fixed output filenames and paths relative to the current working directory.
- External URL retrieval can fail or return changed page content.
- Some scripts depend on the current state of the local HTML server.
- Some implementations use Python's built-in `hash()`, whose values are not guaranteed to remain stable across separate Python processes.
- Historical datasets and outputs may have been generated with different preprocessing or environment states.
- The confusion-matrix ground truth needs independent validation before its metrics are treated as definitive.

Before treating new runs as directly comparable with historical results:

1. Record the dataset workbook and its version.
2. Record whether the stemmed or unstemmed implementation was used.
3. Record the Python and relevant library versions.
4. Preserve the original result as a baseline.
5. Make preprocessing or engineering corrections without changing the research scoring methodology.
6. Rerun the experiment and document any output differences.

Potential future improvements include:

- Refactoring repeated preprocessing and comparison logic.
- Improving HTTP error handling and request timeouts in the research scripts.
- Making dataset and output paths configurable.
- Improving reproducibility of hash-based document representations.
- Adding automated tests for preprocessing and similarity calculations.
- Validating evaluation ground truth.
- Standardizing experiment configuration and result generation.
- Improving scalability for larger document collections.

**Research-methodology constraint:** The existing scoring formulas, coefficients, weights and classification thresholds must remain unchanged during engineering or preprocessing cleanup. Any proposed change to the scoring methodology requires a separate research decision and should be evaluated independently. Corrected preprocessing runs should be documented against the historical baseline rather than silently replacing historical results.

## Research references

### NDD-1

*A Novel and Efficient Approach for Near Duplicate Page Detection in Web Crawling.*

Published: April 2009.

DOI: `10.1109/IADCC.2009.4809238`

[Research paper reference](https://www.researchgate.net/publication/224398723)

### NDD-3

*A Near-Duplicate Detection Algorithm to Facilitate Document Clustering.*

Published: November 2014.

DOI: `10.5121/ijdkp.2014.4604`

[Research paper reference](https://www.researchgate.net/publication/276272813)

## Acknowledgements

This project was completed as a collaborative research effort by Ankit Kumar Singh and Aditya Singh.

The implementations are based on the research publications referenced above. The original research contributions belong to their respective authors.

The project is intended for educational and research purposes, including further investigation and improvements in near-duplicate web document detection.
