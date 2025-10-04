import streamlit as st
from transformers import pipeline
import PyPDF2
import docx
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
from readability import Document
import tempfile
import os
import time

# Load Summarizer Model

@st.cache_resource
def load_model():
    return pipeline("summarization", model="t5-small", device=-1)

summarizer = load_model()


# PDF / DOCX readers

def read_pdf(file):
    reader = PyPDF2.PdfReader(file)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text

def read_docx(file):
    doc = docx.Document(file)
    return "\n".join([para.text for para in doc.paragraphs])


# Selenium Edge Setup

def setup_driver():
    options = webdriver.EdgeOptions()
    options.add_argument('--start-maximized')
    driver = webdriver.Edge(options=options)
    return driver


# Scrape Article URL and save to temp file

def scrape_article_to_file(url):
    driver = setup_driver()
    driver.get(url)
    st.info("Page opened in Edge. Waiting for content to load...")
    time.sleep(3)

    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
    except:
        st.warning("Timeout waiting for page content.")

    html = driver.page_source
    driver.quit()

    doc = Document(html)
    cleaned_html = doc.summary()

    soup = BeautifulSoup(cleaned_html, "html.parser")
    text = soup.get_text(separator="\n").strip()

    temp_file = tempfile.NamedTemporaryFile(delete=False, mode='w', encoding='utf-8', suffix=".txt")
    temp_file.write(text)
    temp_file.close()

    return temp_file.name


# Split text into chunks to avoid memory errors

def chunk_text(text, max_words=500):
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_words):
        chunks.append(" ".join(words[i:i+max_words]))
    return chunks

def summarize_long_text(text, max_chunk_words=500, final_max_length=130, final_min_length=30):

    chunks = chunk_text(text, max_words=max_chunk_words)
    
    intermediate_summary = ""
    for chunk in chunks:
        result = summarizer(chunk, max_length=130, min_length=30, do_sample=False)
        intermediate_summary += result[0]['summary_text'] + " "
    
    final_summary = summarizer(intermediate_summary, max_length=final_max_length, min_length=final_min_length, do_sample=False)
    
    return final_summary[0]['summary_text']


# Streamlit UI

st.set_page_config(page_title="AI Text Summarizer", layout="centered")
st.title("📝 AI Text Summarizer")
st.write("You can paste text, upload a file, or enter a news article URL to summarize.")

option = st.radio("Choose input type:", ["🧾 Paste Text", "📎 Upload File", "🌐 Article URL"])
text_input = ""

# Paste Text

if option == "🧾 Paste Text":
    text_input = st.text_area("Enter your text:", height=250)
    if st.button("Summarize"):
        if len(text_input.strip()) == 0:
            st.warning("No text found! Please paste some text.")
        else:
            with st.spinner("Summarizing..."):
                try:
                    final_summary = summarize_long_text(text_input, max_chunk_words=500, final_max_length=130, final_min_length=30)
                    st.subheader("✨ Summary:")
                    st.success(final_summary)
                except Exception as e:
                    st.error(f"Error during summarization: {e}")


# Upload File

elif option == "📎 Upload File":
    uploaded_file = st.file_uploader("Upload PDF, DOCX, or TXT", type=["pdf", "docx", "txt"])
    if uploaded_file and st.button("Summarize"):
        try:
            if uploaded_file.type == "application/pdf":
                text_input = read_pdf(uploaded_file)
            elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                text_input = read_docx(uploaded_file)
            elif uploaded_file.type == "text/plain":
                text_input = uploaded_file.read().decode("utf-8")

            if len(text_input.strip()) == 0:
                st.warning("File is empty or could not be read.")
            else:
                with st.spinner("Summarizing..."):
                    final_summary = summarize_long_text(text_input, max_chunk_words=500, final_max_length=130, final_min_length=30)
                    st.subheader("✨ Summary:")
                    st.success(final_summary)
        except Exception as e:
            st.error(f"Error: {e}")


# Article URL

elif option == "🌐 Article URL":
    url_input = st.text_input("Enter the full article URL:")
    if st.button("Scrape & Summarize"):
        if url_input.strip() == "":
            st.warning("Please enter a URL first!")
        else:
            with st.spinner("Scraping article, saving to file, and summarizing..."):
                try:
                    temp_filename = scrape_article_to_file(url_input)

                    with open(temp_filename, "r", encoding="utf-8") as f:
                        text_input = f.read()

                    if len(text_input.strip()) == 0:
                        st.warning("No text found in the scraped article.")
                    else:
                        final_summary = summarize_long_text(text_input, max_chunk_words=500, final_max_length=150, final_min_length=100)
                        st.subheader("✨ Summary:")
                        st.success(final_summary)

                    os.remove(temp_filename)

                except Exception as e:
                    st.error(f"Error scraping or summarizing: {e}")
