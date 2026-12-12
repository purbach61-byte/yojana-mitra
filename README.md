# Yojana Mitra · योजना मित्र

A voice guide to Indian government schemes. Ask in your own language, hear the answer spoken back, check which schemes may fit you, and see the documents and steps to apply.

**Live demo:** https://yojana-mitra-pxok.onrender.com

Built for HackOdisha 6.0 (Gnani track) by Purba Chakraborty.

## The problem
Many people who qualify for government schemes never apply because the information is in English or hard to read. Yojana Mitra lets anyone ask by voice in their own language.

## Features
- **Voice assistant** in 10 Indian languages: Hindi, Bengali, English, Tamil, Telugu, Kannada, Malayalam, Marathi, Gujarati, Punjabi
- **Eligibility check:** a few simple questions, no name, Aadhaar, phone or bank details. It says a scheme "may be relevant", never "eligible".
- **Application guide:** documents, step-by-step instructions, dates where verified, and the official link for each scheme
- **Browse schemes** by category, including Odisha's Subhadra Yojana

## How Gnani is used
- **Prisma v3.0** (speech to text) listens to the question
- **Evon v3.5** (language model) finds the matching scheme and writes a short answer using only our verified scheme data
- **Timbre v3.0** (text to speech) speaks the answer in the chosen language

## Safety and privacy
- Answers come only from our scheme list. Every scheme links to its official source.
- Schemes show a "checked on" date, or a warning if not yet re-checked.
- Recordings are deleted right after the answer. No audio or personal details are stored.
- The API key is kept in an environment variable and is not in the code.
- Upload size limit and a daily question limit protect the service.

## Limitations
- **Odia is not supported**, because Gnani's speech models don't offer it yet. Adding it is a small change once it is available.
- Only 12 schemes so far. Details can change, so always confirm on the official website or at your nearest CSC or panchayat office.
- This is an independent hackathon project, not an official government website.

## Run it locally
1. `pip install -r requirements.txt`
2. Create a `.env` file with `GNANI_API_KEY=your_key`
3. `python seed_schemes.py`
4. `python app.py` and open http://127.0.0.1:5000

## Tech
Python, Flask, SQLite, HTML/CSS/JavaScript, Gnani APIs