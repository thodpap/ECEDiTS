from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN

prs = Presentation('thesis_construction/παρουσιαση.pptx')
xml_slides = prs.slides._sldIdLst

# Remove the two text slides we added (they are the last two before Bibliography)
# Let's find them by title
slides_to_remove = []
for slide in prs.slides:
    if slide.shapes.title and slide.shapes.title.text:
        title = slide.shapes.title.text
        if "Αποτελέσματα Μοντέλων" in title or "Αποτελέσματα System LightGBM" in title:
            # We must fetch the xml element
            rId = slide._element.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
            slides_to_remove.append(rId)

elements_to_remove = []
for sldId in xml_slides:
    if sldId.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id') in slides_to_remove:
        elements_to_remove.append(sldId)

for sldId in elements_to_remove:
    xml_slides.remove(sldId)

# --- SLIDE 34 (PM100 Models) ---
layout = prs.slide_layouts[5] # Blank / Title only
slide_models = prs.slides.add_slide(layout)
slide_models.shapes.title.text = "Αποτελέσματα Μοντέλων (PM100 Dataset)"

# Add Table for PM100
rows = 6
cols = 5
left = Inches(0.5)
top = Inches(2.0)
width = Inches(9.0)
height = Inches(3.0)

table_shape = slide_models.shapes.add_table(rows, cols, left, top, width, height)
table = table_shape.table

# Headers
headers = ["Μοντέλο", "MAE (W)", "RMSE (W)", "R²", "WMAPE (%)"]
for i, h in enumerate(headers):
    table.cell(0, i).text = h

data = [
    ["Mean Baseline", "2.782", "7.624", "-0.02", "157.56%"],
    ["MLP Arch B (1024)", "409", "2.886", "0.85", "23.19%"],
    ["1D CNN", "447", "2.588", "0.88", "25.32%"],
    ["LightGBM", "367", "2.253", "0.91", "20.79%"],
    ["GNN Approach", "191", "245", "-0.45", "21.90%"]
]

for row_idx, row_data in enumerate(data):
    for col_idx, val in enumerate(row_data):
        table.cell(row_idx + 1, col_idx).text = val

# Add a conclusion text
txBox = slide_models.shapes.add_textbox(Inches(0.5), Inches(5.5), Inches(9.0), Inches(1.0))
tf = txBox.text_frame
tf.text = "Τελική Επιλογή: Το System LightGBM (3 inputs) προσφέρει το ιδανικό trade-off ακρίβειας/ταχύτητας για Edge."

# --- SLIDE 35 (LightGBM Workloads) ---
slide_wl = prs.slides.add_slide(layout)
slide_wl.shapes.title.text = "Αποτελέσματα System LightGBM (Workloads)"

rows_wl = 9
cols_wl = 3
table_wl_shape = slide_wl.shapes.add_table(rows_wl, cols_wl, left, top, width, height)
table_wl = table_wl_shape.table

headers_wl = ["Workload", "Κατηγορία", "System LightGBM MAPE"]
for i, h in enumerate(headers_wl):
    table_wl.cell(0, i).text = h

data_wl = [
    ["cpu_prime_search", "CPU", "20.5%"],
    ["cpu_compression", "CPU", "21.6%"],
    ["cpu_recursion", "CPU", "22.6%"],
    ["cpu_memory_stress", "CPU", "22.7%"],
    ["cpu_matrix_mul", "CPU", "26.6%"],
    ["gpu_fft_stress", "GPU", "7.7%"],
    ["gpu_memory_stress", "GPU", "13.4%"],
    ["gpu_matrix_mul", "GPU", "21.7%"]
]

for row_idx, row_data in enumerate(data_wl):
    for col_idx, val in enumerate(row_data):
        table_wl.cell(row_idx + 1, col_idx).text = val

txBox_wl = slide_wl.shapes.add_textbox(Inches(0.5), Inches(6.5), Inches(9.0), Inches(1.0))
tf_wl = txBox_wl.text_frame
tf_wl.text = "Συμπέρασμα: Η προσέγγιση προστατεύει τον στόχο, μην επιτρέποντας υπέρβαση του θερμικού ορίου (TDP)."

# Move to before Bibliography
bib_slide_idx = -1
for i, slide in enumerate(prs.slides):
    for shape in slide.shapes:
        if hasattr(shape, 'text') and 'Βιβλιογραφίες' in shape.text:
            bib_slide_idx = i
            break
    if bib_slide_idx != -1:
        break

if bib_slide_idx != -1:
    xml_slides = prs.slides._sldIdLst
    sld_models = xml_slides[-2]
    sld_wl = xml_slides[-1]
    xml_slides.remove(sld_models)
    xml_slides.remove(sld_wl)
    xml_slides.insert(bib_slide_idx, sld_models)
    xml_slides.insert(bib_slide_idx + 1, sld_wl)

prs.save('thesis_construction/παρουσιαση.pptx')
print("Successfully replaced text slides with table slides.")
