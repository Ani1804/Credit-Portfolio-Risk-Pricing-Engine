#!/bin/sh
# Compile the TikZ pipeline diagram (light and dark) and convert to SVG for the web app.
set -e
cd "$(dirname "$0")"
mkdir -p build
for m in light dark; do
  tectonic -X compile --outdir build "pipeline-$m.tex" 
  pdftocairo -svg "build/pipeline-$m.pdf" "../../web/public/diagrams/pipeline-$m.svg"
done
cp build/pipeline-light.pdf pipeline.pdf
