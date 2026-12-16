# AAP reference implementation — documented but NOT built/tested in this
# environment (no Docker available).  Build locally with:
#   docker build -t aap-prototype ./prototype
# L2's subprocess sandbox is NOT containerized by this image either: the
# production isolation requirement (spec §5.3) is about isolating UNTRUSTED
# repro scripts, which needs a nested sandbox profile (e.g. gVisor/Kata)
# configured by the deploying venue.
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY scripts ./scripts
RUN pip install --no-cache-dir -e . --group dev
EXPOSE 8000
ENTRYPOINT ["aap"]
CMD ["serve"]
