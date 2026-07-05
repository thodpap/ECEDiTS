from pptx import Presentation

prs = Presentation('thesis_construction/παρουσιαση.pptx')
xml_slides = prs.slides._sldIdLst

slides_to_remove = []
# 34 and 35 are the old text-based ones. Let's find them.
for s in prs.slides:
    title = ''
    for shape in s.shapes:
        if hasattr(shape, 'text') and shape.text:
            title = shape.text.split('\n')[0]
            break
    if "Αποτελέσματα Μοντέλων (WMAPE" in title or "Αποτελέσματα System LightGBM" in title:
        rId = s._element.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        slides_to_remove.append(rId)

# We might have captured the table slides too. Let's just remove the first 2 we find.
slides_to_remove = slides_to_remove[:2]

elements_to_remove = []
for sldId in xml_slides:
    if sldId.attrib.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id') in slides_to_remove:
        elements_to_remove.append(sldId)

for sldId in elements_to_remove:
    xml_slides.remove(sldId)

prs.save('thesis_construction/παρουσιαση.pptx')
print("Deleted duplicate slides.")
