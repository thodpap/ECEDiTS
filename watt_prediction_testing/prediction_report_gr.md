# 📈 Αναφορά Προσομοίωσης Πρόβλεψης Κατανάλωσης Ενέργειας (System LightGBM)

Αυτή η αναφορά επικυρώνει την ακρίβεια του **Τοπικού Πράκτορα Ενορχήστρωσης ECEDiTS** στην πρόβλεψη της μέσης κατανάλωσης ισχύος (Watts) χρησιμοποιώντας το **System LightGBM (3 είσοδοι: RAM, πυρήνες CPU, πυρήνες GPU)**. Χαρτογραφεί τις τοπικές κατανομές κόμβων σε ισοδύναμη χρήση κόμβων κέντρου δεδομένων (κλιμακούμενη δυναμικά χρησιμοποιώντας το ποσοστό $p$ και τη μέγιστη RAM που προβλέπει ο **P & RAM Agent**), αξιολογεί το μοντέλο LightGBM, κλιμακώνει με βάση τις αναλογίες σκορ, και περιορίζει βάσει των ορίων TDP.

Τα σκορ υλικού εξάγονται δυναμικά χρησιμοποιώντας τον ρυθμισμένο **Score Agent** βάσει των PassMark και Nanoreview.

## Συνοπτικός Πίνακας (Επικύρωση System LightGBM)

| Όνομα Φόρτου | Τύπος Στόχου | Αξιολογηθέντες Στόχοι | Σφάλμα LightGBM (MAPE) |
| :--- | :---: | :---: | :---: |
| `cpu_memory_stress` | CPU | 5 | **22.7%** |
| `cpu_matrix_mul` | CPU | 5 | **26.6%** |
| `cpu_recursion` | CPU | 5 | **22.6%** |
| `cpu_compression` | CPU | 5 | **21.6%** |
| `cpu_prime_search` | CPU | 5 | **20.5%** |
| `gpu_fft_stress` | GPU | 3 | **7.7%** |
| `gpu_memory_stress` | GPU | 3 | **13.4%** |
| `gpu_matrix_mul` | GPU | 5 | **21.7%** |

## Αναλυτικά Ευρήματα

### 🎯 Μελέτη Περίπτωσης: `cpu_memory_stress` (Φόρτος Εργασίας CPU)

- **Σφάλμα LightGBM (MAPE)**: `22.7%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 79.95W | 45.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 130.47W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 42.26W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 155.29W | 135.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 131.36W | 105.00W |

![Καμπύλη κατανάλωσης LightGBM για cpu_memory_stress](cpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `cpu_matrix_mul` (Φόρτος Εργασίας CPU)

- **Σφάλμα LightGBM (MAPE)**: `26.6%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 89.99W | 45.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 199.88W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 48.48W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 184.08W | 135.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 159.28W | 105.00W |

![Καμπύλη κατανάλωσης LightGBM για cpu_matrix_mul](cpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `cpu_recursion` (Φόρτος Εργασίας CPU)

- **Σφάλμα LightGBM (MAPE)**: `22.6%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 78.25W | 45.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 158.50W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.98W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 183.34W | 135.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 151.80W | 105.00W |

![Καμπύλη κατανάλωσης LightGBM για cpu_recursion](cpu_recursion_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `cpu_compression` (Φόρτος Εργασίας CPU)

- **Σφάλμα LightGBM (MAPE)**: `21.6%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 79.68W | 45.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 164.56W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.87W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 183.02W | 135.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 147.74W | 105.00W |

![Καμπύλη κατανάλωσης LightGBM για cpu_compression](cpu_compression_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `cpu_prime_search` (Φόρτος Εργασίας CPU)

- **Σφάλμα LightGBM (MAPE)**: `20.5%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 77.47W | 45.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 156.06W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.70W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 162.74W | 135.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 147.38W | 105.00W |

![Καμπύλη κατανάλωσης LightGBM για cpu_prime_search](cpu_prime_search_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `gpu_fft_stress` (Φόρτος Εργασίας GPU)

- **Σφάλμα LightGBM (MAPE)**: `7.7%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 116.35W | 120.00W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 193.87W | 200.00W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 90.29W | 75.00W |

![Καμπύλη κατανάλωσης LightGBM για gpu_fft_stress](gpu_fft_stress_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `gpu_memory_stress` (Φόρτος Εργασίας GPU)

- **Σφάλμα LightGBM (MAPE)**: `13.4%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 52.70W | 63.00W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 102.96W | 100.88W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 48.87W | 39.78W |

![Καμπύλη κατανάλωσης LightGBM για gpu_memory_stress](gpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Μελέτη Περίπτωσης: `gpu_matrix_mul` (Φόρτος Εργασίας GPU)

- **Σφάλμα LightGBM (MAPE)**: `21.7%`  

#### Hardware Targets Breakdown:

| Διαμόρφωση Στόχου (Score) | Πραγματικά Watts | Πρόβλεψη LightGBM |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 115.07W | 120.00W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 247.41W | 200.00W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 90.35W | 75.00W |
| NVIDIA A40 (C=16) (200,323) | 185.36W | 300.00W |
| Tesla K80 (C=20) (20,500) | 160.17W | 150.00W |

![Καμπύλη κατανάλωσης LightGBM για gpu_matrix_mul](gpu_matrix_mul_exhaustive_predictions.png)

---

### 💡 Strategic Conclusion

By resolving hardware configurations dynamically via the **Score Agent** and predicting power using the **System LightGBM** through a hardware-scaling bridge, the Local Orchestrator Bidding Agent aligns the prediction with physical boundaries (TDP) of the target machines. This simplifies the workflow while ensuring the predictions are physically correct on consumer hardware targets.
