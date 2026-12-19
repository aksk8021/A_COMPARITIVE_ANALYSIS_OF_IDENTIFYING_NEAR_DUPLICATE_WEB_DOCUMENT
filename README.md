# Comparative Analysis of Identifying Near-Duplicate Web Documents

## Overview

This repository contains a research project focused on identifying near-duplicate web documents using different document similarity detection approaches.

The project implements and compares two research-based Near-Duplicate Detection (NDD) algorithms:

- **NDD-1:** Based on the research paper *A Novel and Efficient Approach for Near Duplicate Page Detection in Web Crawling* (2009).
- **NDD-3:** Based on the research paper *A Near-Duplicate Detection Algorithm to Facilitate Document Clustering* (2014).

The experiments evaluate both algorithms using stemmed and unstemmed document representations to understand how text preprocessing affects near-duplicate detection.

The primary objective is to study the effectiveness of these approaches in identifying documents that contain substantially similar textual content, even when they are not completely identical.

## Research Objectives

The project explores the following:

1. Implement two different near-duplicate detection approaches.
2. Extract textual content from web documents.
3. Evaluate the effect of stemming and stop-word removal on document similarity.
4. Compare documents using their extracted textual representations.
5. Classify document pairs as unique, suspicious, or near-duplicates.
6. Analyze experimental results using generated spreadsheets and statistical outputs.

## Algorithms

### 1. NDD-1

NDD-1 is based on the research paper:

*A Novel and Efficient Approach for Near Duplicate Page Detection in Web Crawling.*

The implementation extracts paragraph content from HTML documents and performs text preprocessing.

The general processing workflow includes:

1. Fetching HTML content from the document URL.
2. Extracting text from paragraph (`<p>`) elements.
3. Removing punctuation and unnecessary whitespace.
4. Removing English stop words.
5. Calculating word frequencies.
6. Selecting the top 15 frequently occurring words.
7. Comparing the selected words, their frequencies and their positions across document pairs.
8. Calculating the similarity score using the SDC, SDT and SSM components implemented in the research code.
9. Classifying document pairs using the configured SSM threshold.

The repository contains separate stemmed and unstemmed implementations.

### 2. NDD-3

NDD-3 is based on the research paper:

*A Near-Duplicate Detection Algorithm to Facilitate Document Clustering.*

Unlike NDD-1, this implementation uses word representations based on hashing and compares the resulting document representations.

The general workflow includes:

1. Fetching HTML content from the supplied document URLs.
2. Extracting paragraph text.
3. Removing punctuation and stop words.
4. Applying Porter stemming when using the stemmed implementation.
5. Generating hash values for the processed words.
6. Comparing the hash representations of document pairs.
7. Calculating a similarity percentage.
8. Classifying the document pairs based on the configured thresholds.

The current implementation uses the following classification thresholds:

| Similarity score | Classification |
|---|---|
| ≤ 60% | Unique |
| > 60% and < 80% | Suspicious |
| ≥ 80% | Near Duplicate (NDD) |

These thresholds reflect the existing implementation and should not be interpreted as universally applicable thresholds.

## Experimental Configurations

Both algorithms have stemmed and unstemmed implementations.

| Algorithm | Configuration |
|---|---|
| NDD-1 | Stemmed |
| NDD-1 | Unstemmed |
| NDD-3 | Stemmed |
| NDD-3 | Unstemmed |

This allows the experimental results to be evaluated across different preprocessing configurations.

## Repository Structure

```text
.
├── Comparative_Analysis_Identifying_NDD.pdf
│
├── Localhost/
│   ├── app.py
│   ├── generate_url_dataset.py
│   ├── validate_document_dataset.py
│   ├── requirements.txt
│   ├── verification_of_datasets.ipynb  # Historical validation notebook
│   ├── tests/
│   │   └── test_localhost.py
│   └── templates/
│       ├── root.html
│       ├── p1.html
│       ├── p2.html
│       └── ... p802.html
│
├── NEAR_DUPLICATE_DETECTION_FINAL/
│   ├── ndd_1/
│   │   ├── ndd_01.py
│   │   ├── ndd_01_stemmed.py
│   │   ├── ndd_01_unstemmed.py
│   │   ├── dataset_used/
│   │   ├── results/
│   │   └── confusion_matrix/
│   │
│   └── ndd_3/
│       ├── ndd_03_stemmed.py
│       ├── ndd_03_unstemmed.py
│       ├── final_dataset_used/
│       ├── final_results/
│       ├── result/
│       └── confusion_matrix/
│
├── pyvspy/
│   ├── automated_and_dataset_writing/
│   └── dataset/
│
├── renamer/
│   └── the_renamer.py
│
├── graph/
│   └── graph.xlsx
│
└── README.md
```

*Note: This is a simplified representation of the repository. Some experimental notebooks, intermediate datasets and generated result files are omitted.*

## Technology Stack

The project primarily uses Python and the following libraries:

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| Flask | Local web server for serving HTML documents |
| Requests | Retrieving document content |
| BeautifulSoup | HTML parsing and text extraction |
| NLTK | Stop-word removal and Porter stemming |
| Pandas | Dataset processing and result analysis |
| NumPy | Numerical operations |
| xlwt | Generating Excel `.xls` result files |
| Jupyter Notebook | Experimentation and validation |

## Execution

### Prerequisites

- Python installed.
- Required Python dependencies installed.
- NLTK English stop-word corpus available.
- Experimental datasets and their expected directory structure available.

Install the main dependencies:

```bash
pip install flask requests beautifulsoup4 nltk pandas numpy xlwt xlrd openpyxl
```

Download the NLTK stop-word corpus:

```python
import nltk
nltk.download("stopwords")
```

### Step 1: Start the Local Document Server

Navigate to the `Localhost` directory:

```bash
cd Localhost
```

Start the Flask application:

```bash
python app.py
```

The original application is configured to run on:

```text
http://127.0.0.1:8000
```

The server exposes the HTML documents through numbered endpoints, which are subsequently used by the detection scripts.

### Step 2: Prepare the Dataset

Prepare an Excel dataset containing a column named:

```text
links
```

Each row should contain a document URL accessible to the local document server.

For example:

| links |
|---|
| http://127.0.0.1:8000/p1 |
| http://127.0.0.1:8000/p2 |
| http://127.0.0.1:8000/p3 |

### Step 3: Execute the Detection Algorithm

Navigate to the corresponding algorithm directory.

For example, to execute NDD-3:

```bash
cd NEAR_DUPLICATE_DETECTION_FINAL/ndd_3
```

Execute the desired implementation:

```bash
python ndd_03_stemmed.py
```

or:

```bash
python ndd_03_unstemmed.py
```

The existing scripts request the Excel dataset filename through standard input.

For example:

```text
u100.xls
```

NDD-1 can be executed similarly using its corresponding stemmed or unstemmed implementation.

**Important:** The original scripts rely on particular working directories and dataset locations. The commands above illustrate the execution workflow; paths may need adjustment depending on where the files are stored.

## Localhost Utilities

The `Localhost/` directory provides a small Flask server for hosting the 802 HTML documents used by the research scripts. It also contains utilities to generate a URL workbook and check for exact matches in extracted paragraph text.

### Install dependencies

From the repository root:

```bash
python -m pip install -r Localhost/requirements.txt
```

Python 3.9 or newer is recommended.

### Start the document server

```bash
cd Localhost
python app.py
```

The server listens on `http://127.0.0.1:8000`. The root endpoint serves `templates/root.html`, and numbered endpoints such as `/p1` and `/p802` serve their corresponding HTML templates. A page that does not exist returns HTTP 404.

### Generate the local URL workbook

In a second terminal, from the `Localhost/` directory:

```bash
python generate_url_dataset.py
```

This creates `local_document_urls.xls` with a `links` column containing the 802 local document URLs.

### Validate exact document matches

With the Flask server running, execute:

```bash
python validate_document_dataset.py local_document_urls.xls
```

The validator extracts paragraph text from each URL and compares the first 400 words by exact token sequence. It writes matching URL pairs to `res.txt`, replacing any previous report. Optional settings are available:

```bash
python validate_document_dataset.py local_document_urls.xls --word-limit 400 --timeout 15 --output res.txt
```

This utility is an exact-prefix dataset check; it is not either of the repository's NDD-1 or NDD-3 similarity algorithms. Invalid URLs, failed HTTP requests, and documents with no extractable paragraph text are reported as errors rather than treated as matching empty documents.

### Run Localhost tests

From the repository root:

```bash
python -m pytest Localhost/tests
```

The tests cover the Flask root and numbered routes, missing-page responses, URL validation, empty document content, HTTP failures, and exact pair comparison.

### Historical validation notebook

`Localhost/verification_of_datasets.ipynb` is retained as a historical research artifact. Its original implementation compares the first 2,000 words and has older request and output handling. It is not the maintained validator; use `validate_document_dataset.py` for the current workflow. The notebook has been kept unchanged to preserve the original experiment record.

## Experimental Results

The repository contains experimental outputs, including:

- Generated Excel spreadsheets containing document-pair comparisons.
- Text files containing aggregate classification results.
- Confusion matrix calculations and associated outputs.
- Graph data used for comparative analysis.

The results can be used to examine the differences between NDD-1 and NDD-3 and the effects of stemming and unstemmed preprocessing.

## Research References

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

## Limitations and Future Improvements

The existing implementation was developed primarily for experimental and research purposes.

Potential improvements include:

- Refactoring repeated preprocessing and comparison logic.
- Replacing hardcoded Flask routes with dynamic document routing.
- Improving error handling and HTTP request timeouts.
- Making dataset paths configurable.
- Improving reproducibility of hash-based document representations.
- Adding automated tests for preprocessing and similarity calculations.
- Standardizing experimental result generation.
- Improving scalability when comparing larger document collections.

## Acknowledgements

This project was completed as a collaborative research effort by Ankit Kumar Singh and Aditya Singh.

The implementations are based on the research publications referenced above. The original research contributions belong to their respective authors.

The project is intended for educational and research purposes, including further investigation and improvements in near-duplicate web document detection.