FROM python:3.12-slim
WORKDIR /vault
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY .streamlit .streamlit
COPY app.py core.py review.py database.py ./
ENV HOME=/tmp
USER 10001
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--browser.gatherUsageStats=false","--server.maxUploadSize=40"]
