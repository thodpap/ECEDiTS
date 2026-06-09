# =============================================================================
# MAKEFILE FOR THESIS AUTOPRODUCTION
# Handles compilation, dependency tracking, automatic bibliography generation,
# watching for file changes, and cleanup.
# =============================================================================

MAIN = main
COMPILER = pdflatex
LATEXMK = latexmk
BIBTEX = bibtex

.PHONY: all pdf manual watch clean cleanall

# Default target
all: pdf

# Compile the thesis using latexmk (fully automated)
pdf:
	@echo "Compiling thesis via latexmk..."
	$(LATEXMK) -pdf -pdflatex="$(COMPILER) -interaction=nonstopmode" $(MAIN).tex
	@echo "Build successful! Created $(MAIN).pdf."

# Fallback manual multi-pass compilation (in case latexmk has issues)
manual:
	@echo "Running manual multi-pass compilation..."
	$(COMPILER) -interaction=nonstopmode $(MAIN).tex
	$(BIBTEX) $(MAIN)
	$(COMPILER) -interaction=nonstopmode $(MAIN).tex
	$(COMPILER) -interaction=nonstopmode $(MAIN).tex
	@echo "Manual build complete."

# Watch mode: Automatically rebuild the PDF whenever any source file changes
watch:
	@echo "Starting watch mode (Press Ctrl+C to stop)..."
	$(LATEXMK) -pvc -pdf -pdflatex="$(COMPILER) -interaction=nonstopmode" $(MAIN).tex

# Clean auxiliary files generated during compilation
clean:
	@echo "Cleaning intermediate build files..."
	$(LATEXMK) -c
	rm -f $(MAIN).bbl $(MAIN).run.xml $(MAIN).bcf $(MAIN).blg
	rm -f chapters/*.aux frontmatter/*.aux
	@echo "Clean complete."

# Clean all generated files, including the final PDF
cleanall: clean
	@echo "Removing final PDF..."
	$(LATEXMK) -C
	rm -f $(MAIN).pdf
	@echo "Full clean complete."
