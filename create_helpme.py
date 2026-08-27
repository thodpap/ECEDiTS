import os
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

def add_entry(doc, chapter_section, case_study, placeholder, image_path):
    p = doc.add_paragraph()
    p.add_run(f"Section: ").bold = True
    p.add_run(f"{chapter_section}\n")
    p.add_run(f"Case Study: ").bold = True
    p.add_run(f"{case_study}\n")
    p.add_run(f"Text in ODT to replace: ").bold = True
    p.add_run(f"Διάγραμμα: {placeholder}\n")
    
    # Try adding the picture
    try:
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.add_run().add_picture(image_path, width=Inches(6.0))
    except Exception as e:
        p_err = doc.add_paragraph()
        p_err.add_run(f"[Could not load image: {image_path} - {e}]").italic = True
        
    doc.add_paragraph("-" * 40)

def main():
    doc = Document()
    doc.add_heading('Guide for Inserting Missing PNGs', 0)
    
    doc.add_heading('Part 1: Time Prediction Graphs (Section 7.2.3)', level=1)
    
    time_tests = [
        ("cpu_memory_stress", "cpu_memory_stress_exhaustive_predictions.png"),
        ("cpu_matrix_mul", "cpu_matrix_mul_exhaustive_predictions.png"),
        ("cpu_recursion", "cpu_recursion_exhaustive_predictions.png"),
        ("cpu_compression", "cpu_compression_exhaustive_predictions.png"),
        ("cpu_prime_search", "cpu_prime_search_exhaustive_predictions.png"),
        ("gpu_fft_stress", "gpu_fft_stress_exhaustive_predictions.png"),
        ("gpu_memory_stress", "gpu_memory_stress_exhaustive_predictions.png"),
        ("gpu_matrix_mul", "gpu_matrix_mul_exhaustive_predictions.png"),
    ]
    
    for case, img in time_tests:
        add_entry(
            doc, 
            "7.2.3 Εξαντλητικά Αποτελέσματα Πρόβλεψης Χρόνου", 
            case, 
            img, 
            f"/home/nikosthedev/Desktop/ECEDiTS/time_prediction_testing/{img}"
        )
        
    doc.add_heading('Part 2: Watt Prediction Graphs (Section 7.2.4)', level=1)
    
    for case, img in time_tests:
        add_entry(
            doc, 
            "7.2.4 Εξαντλητικά Αποτελέσματα Πρόβλεψης Κατανάλωσης", 
            case, 
            img, 
            f"/home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/{img}"
        )

    doc.save('/home/nikosthedev/Desktop/ECEDiTS/helpme.docx')

if __name__ == '__main__':
    main()
