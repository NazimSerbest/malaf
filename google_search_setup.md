# Google Search API Setup for Author Dates

## Prerequisites

1. **Google Cloud Console Account**: https://console.cloud.google.com/
2. **Google Custom Search API Enabled**
3. **Custom Search Engine Created**

## Setup Steps

### 1. Create Google Cloud Project
```bash
# Go to https://console.cloud.google.com/
# Create a new project or select existing one
```

### 2. Enable Custom Search API
1. Go to "APIs & Services" > "Library"
2. Search for "Custom Search JSON API"
3. Click "Enable"

### 3. Create API Key
1. Go to "APIs & Services" > "Credentials"
2. Click "Create Credentials" > "API Key"
3. Copy the API key and keep it secure

### 4. Create Custom Search Engine
1. Go to https://cse.google.com/
2. Click "New search engine"
3. Configure:
   - **Sites to search**: Leave blank (search entire web)
   - **Name**: "Ancient Authors Search"
   - **Language**: English
4. Click "Create"
5. Go to "Setup" tab and copy the "Search engine ID"

### 5. Configure the Script

Edit `google_search_author_dates.py` and set:

```python
GOOGLE_API_KEY = "your_actual_api_key_here"
GOOGLE_CSE_ID = "your_actual_search_engine_id_here"
```

## Usage

### Install Dependencies
```bash
pip install google-api-python-client pandas
```

### Run the Script
```bash
python google_search_author_dates.py
```

### Expected Output
- Input: `unique_authors_cleaned.csv`
- Output: `author_dates_from_google.csv`
- Format:
```csv
author,Earliest Year,Latest Year
Homer,800 BC,700 BC
Plato,428 BC,348 BC
Aristotle,384 BC,322 BC
...
```

## Cost Information

- **Free Tier**: 100 queries per day
- **Paid**: $5 per 1,000 queries after free tier
- **Our usage**: ~400 authors × 5 queries each = ~2,000 queries = ~$10

## Troubleshooting

### Common Errors

1. **API Key Issues**:
   ```
   Error: <HttpError 403>
   ```
   - Check API key is correct
   - Ensure Custom Search API is enabled

2. **Search Engine Issues**:
   ```
   Error: <HttpError 400>
   ```
   - Check search engine ID is correct
   - Ensure search engine is configured for whole web search

3. **Rate Limiting**:
   ```
   Error: <HttpError 429>
   ```
   - Add longer delays between requests
   - Consider upgrading to paid tier

### Rate Limiting
The script includes delays, but you may need to adjust:
```python
time.sleep(2.0)  # Increase if hitting rate limits
```

## Alternative Approach

If Google API setup is too complex, you can manually research dates using the generated queries:

```python
queries = generate_search_queries("Homer")
# Returns:
# ['earliest and latest possible years for Homer ancient author',
#  'biography and dates of Homer ancient author',
#  'floruit or lifespan of Homer ancient author',
#  'Homer ancient author birth death dates',
#  'Homer ancient Greek Roman author dates']
```

Then manually search these queries and populate the dates CSV.

## Integration with Existing Workflow

After getting dates from Google, you can:

1. **Review** the `author_dates_from_google.csv`
2. **Convert** BC/AD format to our internal date format
3. **Import** using the existing population command

The Google search approach should find many more dates than Wikidata alone, especially for famous ancient authors who have extensive online biographical information.


