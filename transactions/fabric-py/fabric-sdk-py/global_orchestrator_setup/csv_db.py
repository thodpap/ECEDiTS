import csv
import os
import threading
from datetime import datetime

class CsvCursor:
    def __init__(self, db):
        self.db = db
        self.last_results = []

    def execute(self, sql, params=None):
        sql = sql.strip().replace('\n', ' ').replace('  ', ' ')
        params = params or ()
        
        # Simple INSERT/REPLACE parser
        if sql.upper().startswith("INSERT INTO") or sql.upper().startswith("REPLACE INTO") or sql.upper().startswith("INSERT IGNORE INTO"):
            parts = sql.split()
            # Handle INSERT IGNORE INTO
            table_idx = 3 if "IGNORE" in sql.upper() else 2
            table = parts[table_idx].strip('`() ')
            
            # Extract columns and values
            cols_start = sql.find('(')
            cols_end = sql.find(')')
            cols_part = sql[cols_start+1 : cols_end].split(',')
            cols = [c.strip('` ') for c in cols_part]
            row = dict(zip(cols, params))
            
            if sql.upper().startswith("REPLACE INTO"):
                # Use the first column as PK
                pk_col = cols[0]
                pk_val = next((v for k, v in row.items() if k.lower() == pk_col.lower()), None)
                if pk_val is not None:
                    self.db.update(table, pk_col, pk_val, row)
                    # If update didn't happen (row not exists), insert it
                    rows = self.db.query(table)
                    if not any(str(next((v for k, v in r.items() if k.lower() == pk_col.lower()), None)) == str(pk_val) for r in rows):
                        self.db.insert(table, row)
            elif "IGNORE" in sql.upper():
                # For telemetry, avoid duplicates if workload_id and timestamp match
                rows = self.db.query(table)
                # Check for existing row with same ID/Timestamp if applicable
                is_duplicate = False
                if 'workload_id' in row and 'timestamp' in row:
                    is_duplicate = any(str(r.get('workload_id')) == str(row['workload_id']) and str(r.get('timestamp')) == str(row['timestamp']) for r in rows)
                
                if not is_duplicate:
                    self.db.insert(table, row)
            else:
                self.db.insert(table, row)
            
        # Simple SELECT parser
        elif sql.upper().startswith("SELECT"):
            parts = sql.upper().split()
            from_idx = parts.index("FROM")
            table = parts[from_idx + 1].strip('` ')
            results = self.db.query(table)
            
            # Simple WHERE clause
            if "WHERE" in sql.upper():
                where_part = sql.upper()[sql.upper().find("WHERE") + 6:]
                # e.g. workload_id = %s or workload_id = 'abc'
                col = where_part.split('=')[0].strip('` ').lower()
                
                # Find value
                if '%S' in where_part:
                    val = params[0] if params else None
                else:
                    # Try to extract from string: workload_id = '...'
                    val_part = where_part.split('=')[1].strip().split()[0].strip("'\"")
                    val = val_part

                results = [r for r in results if any(str(r.get(k)).lower() == str(val).lower() for k in r if k.lower() == col)]

            # Simple ORDER BY
            if "ORDER BY" in sql.upper():
                order_part = sql.upper()[sql.upper().find("ORDER BY") + 9:].split()
                col = order_part[0].strip('` ').lower()
                desc = "DESC" in [p.upper() for p in order_part]
                results.sort(key=lambda x: next((v for k, v in x.items() if k.lower() == col), ''), reverse=desc)

            # Simple LIMIT
            if "LIMIT" in sql.upper():
                limit_part = sql.upper()[sql.upper().find("LIMIT") + 6:].split()
                limit = int(params[-1]) if params and sql.count('%s') > 0 else int(limit_part[0])
                results = results[:limit]
            
            self.last_results = results

        # Simple UPDATE parser
        elif sql.upper().startswith("UPDATE"):
            # Normalize sql to single line for easier parsing
            normalized_sql = sql.replace('\n', ' ').replace('\t', ' ')
            while '  ' in normalized_sql: normalized_sql = normalized_sql.replace('  ', ' ')
            
            parts = normalized_sql.split()
            table = parts[1].strip('` ')
            
            # Extract everything between SET and WHERE
            set_start = normalized_sql.upper().find("SET") + 3
            where_start = normalized_sql.upper().find("WHERE")
            set_clause = normalized_sql[set_start:where_start].strip()
            
            # Parse SET clause: col1 = %s, col2 = %s
            # Note: params contains all %s values in order
            set_pairs = [p.strip() for p in set_clause.split(',')]
            update_dict = {}
            param_idx = 0
            for pair in set_pairs:
                col = pair.split('=')[0].strip('` ')
                if '%s' in pair.lower():
                    update_dict[col] = params[param_idx]
                    param_idx += 1
                else:
                    # literal value
                    val = pair.split('=')[1].strip().strip("'\"")
                    update_dict[col] = val
            
            # Parse WHERE clause
            where_clause = normalized_sql[where_start + 5:].strip()
            where_col = where_clause.split('=')[0].strip('` ')
            where_val = params[param_idx] if '%s' in where_clause.lower() else where_clause.split('=')[1].strip().strip("'\"")
            
            self.db.update(table, where_col, where_val, update_dict)

        # Simple DELETE parser
        elif sql.upper().startswith("DELETE FROM"):
            parts = sql.split()
            table = parts[2].strip('` ')
            if "WHERE" in sql.upper():
                where_part = sql.upper()[sql.upper().find("WHERE") + 6:]
                if "IN" in where_part:
                    # DELETE FROM table WHERE col IN (%s, %s)
                    col = where_part.split()[0].strip('` ')
                    self.db.delete_in(table, col, params)

    def fetchall(self):
        return self.last_results

    def fetchone(self):
        return self.last_results[0] if self.last_results else None

    def close(self):
        pass

class CsvConnection:
    def __init__(self, db):
        self.db = db

    def cursor(self, dictionary=True):
        return CsvCursor(self.db)

    def commit(self):
        pass

    def close(self):
        pass

class CsvDb:
    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)
        self.lock = threading.Lock()

    def _get_path(self, table):
        return os.path.join(self.directory, f"{table.lower()}.csv")

    def query(self, table):
        path = self._get_path(table)
        if not os.path.exists(path):
            return []
        with self.lock:
            with open(path, 'r', newline='') as f:
                return list(csv.DictReader(f))

    def insert(self, table, row):
        path = self._get_path(table)
        exists = os.path.exists(path)
        with self.lock:
            # Ensure timestamp if not present
            if 'timestamp' not in row and 'start_time' not in row:
                now = datetime.now().isoformat()
                if table.lower() == 'auctions':
                    row['start_time'] = now
                else:
                    row['timestamp'] = now

            if exists:
                rows = []
                fieldnames = []
                with open(path, 'r', newline='') as f:
                    reader = csv.DictReader(f)
                    fieldnames = list(reader.fieldnames) if reader.fieldnames else []
                    rows = list(reader)
                
                # Check for new columns
                new_cols = [k for k in row.keys() if k not in fieldnames]
                if new_cols:
                    fieldnames.extend(new_cols)
                    rows.append(row)
                    with open(path, 'w', newline='') as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames)
                        writer.writeheader()
                        writer.writerows(rows)
                else:
                    with open(path, 'a', newline='') as f:
                        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
                        writer.writerow(row)
            else:
                fieldnames = list(row.keys())
                with open(path, 'w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerow(row)

    def update(self, table, where_col, where_val, update_dict):
        path = self._get_path(table)
        if not os.path.exists(path): return
        with self.lock:
            rows = []
            fieldnames = []
            with open(path, 'r', newline='') as f:
                reader = csv.DictReader(f)
                fieldnames = list(reader.fieldnames) if reader.fieldnames else []
                rows = list(reader)
            
            # Update rows and track any new columns
            new_cols = set()
            updated = False
            for row in rows:
                if str(row.get(where_col)) == str(where_val) or str(row.get(where_col.lower())) == str(where_val):
                    row.update(update_dict)
                    updated = True
                    for k in update_dict.keys():
                        if k not in fieldnames:
                            new_cols.add(k)
            
            if not updated:
                return

            if new_cols:
                fieldnames.extend(sorted(list(new_cols)))
            
            with open(path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

    def delete_in(self, table, col, vals):
        path = self._get_path(table)
        if not os.path.exists(path): return
        with self.lock:
            rows = []
            fieldnames = []
            with open(path, 'r', newline='') as f:
                reader = csv.DictReader(f)
                fieldnames = reader.fieldnames
                rows = list(reader)
            
            vals_str = [str(v) for v in vals]
            rows = [r for r in rows if str(r.get(col)) not in vals_str and str(r.get(col.lower())) not in vals_str]
            
            with open(path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

    def connect(self, **kwargs):
        return CsvConnection(self)

# Singleton instance
db_instance = CsvDb(os.getenv("DB_DIR", "./db_data"))

def connect(**kwargs):
    return db_instance.connect(**kwargs)
