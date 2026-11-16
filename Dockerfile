FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends mawk \
    && rm -rf /var/lib/apt/lists/*
COPY requirements/runtime.lock ./requirements/runtime.lock
RUN pip install --no-cache-dir -r requirements/runtime.lock \
    && groupadd --gid 10001 viya \
    && useradd --uid 10001 --gid viya --no-create-home viya \
    && mkdir /data && chown viya:viya /data
COPY app ./app
COPY collectors/sas94/sas94_json.awk collectors/sas94/parse_sas94_files.awk collectors/sas94/parse_sas94_system.awk collectors/sas94/parse_sas94_results.awk ./collectors/sas94/
COPY report-templates/viya4/SAS_Viya_Platform_Installation_Report_Template_v2.docx ./report-templates/viya4/
COPY report-templates/sas94/SAS94_Installation_Report_Template.docx ./report-templates/sas94/
USER viya
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import json,urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:8000/health'))['status']=='ok'"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
