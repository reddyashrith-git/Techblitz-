import csv
import os
from openpyxl import load_workbook
import xlrd


HEADER_ALIASES = {
    'question_text': ('question', 'question text', 'questions', 'prompt', 'mcq', 'question statement'),
    'option_a': ('option a', 'a', 'choice a', 'optiona', 'option 1', 'choice 1'),
    'option_b': ('option b', 'b', 'choice b', 'optionb', 'option 2', 'choice 2'),
    'option_c': ('option c', 'c', 'choice c', 'optionc', 'option 3', 'choice 3'),
    'option_d': ('option d', 'd', 'choice d', 'optiond', 'option 4', 'choice 4'),
    'correct_answer': ('correct answer', 'answer', 'correct', 'answer key', 'key', 'correct option', 'correct answer option'),
    'marks': ('marks', 'score', 'points'),
    'topic': ('topic', 'subject', 'category'),
    'difficulty': ('difficulty', 'level'),
    'explanation': ('explanation', 'solution', 'reason'),
}


def normalize_header(value):
    return str(value or '').strip().lower().replace('_', ' ').replace('-', ' ')


def detect_columns(headers):
    mapping = {}
    normalized = {normalize_header(header): index for index, header in enumerate(headers)}
    for field, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                mapping[field] = normalized[alias]
                break
    return mapping


def read_rows(file_path):
    extension = os.path.splitext(file_path)[1].lower()
    if extension == '.csv':
        with open(file_path, 'r', encoding='utf-8-sig', newline='') as handle:
            reader = csv.reader(handle)
            rows = list(reader)
        return rows
    if extension == '.xls':
        workbook = xlrd.open_workbook(file_path)
        worksheet = workbook.sheet_by_index(0)
        return [worksheet.row_values(index) for index in range(worksheet.nrows)]
    workbook = load_workbook(file_path, data_only=True)
    worksheet = workbook.active
    return [[cell.value for cell in row] for row in worksheet.iter_rows()]


def preview_question_import(file_path, column_map=None):
    rows = read_rows(file_path)
    if not rows:
        return {'success': False, 'error': 'The uploaded file is empty.'}

    headers = [str(value).strip() if value is not None else '' for value in rows[0]]
    mapping = column_map or detect_columns(headers)

    if isinstance(mapping, dict):
        mapping = {key: int(value) for key, value in mapping.items() if str(value).isdigit()}

    records = []
    errors = []
    for row_number, row in enumerate(rows[1:], start=2):
        if not any(value not in (None, '') for value in row):
            continue

        def get(field):
            index = mapping.get(field)
            return str(row[index]).strip() if index is not None and index < len(row) and row[index] is not None else ''

        correct_answer = get('correct_answer').upper()
        if correct_answer in ('OPTION A', 'CHOICE A'):
            correct_answer = 'A'
        elif correct_answer in ('OPTION B', 'CHOICE B'):
            correct_answer = 'B'
        elif correct_answer in ('OPTION C', 'CHOICE C'):
            correct_answer = 'C'
        elif correct_answer in ('OPTION D', 'CHOICE D'):
            correct_answer = 'D'
        elif len(correct_answer) > 1:
            answer_option = {'A': get('option_a').upper(), 'B': get('option_b').upper(),
                             'C': get('option_c').upper(), 'D': get('option_d').upper()}
            correct_answer = next((letter for letter, option in answer_option.items() if option == correct_answer), '')
        record = {
            'question_text': get('question_text'),
            'option_a': get('option_a'),
            'option_b': get('option_b'),
            'option_c': get('option_c'),
            'option_d': get('option_d'),
            'correct_answer': correct_answer,
            'marks': get('marks') or '1',
            'topic': get('topic') or 'General',
            'difficulty': get('difficulty') or 'Medium',
            'explanation': get('explanation'),
        }

        row_errors = []
        if not record['question_text']:
            row_errors.append('Missing question')
        for option in ('option_a', 'option_b', 'option_c', 'option_d'):
            if not record[option]:
                row_errors.append(f'Missing {option}')
        if record['correct_answer'] not in ('A', 'B', 'C', 'D'):
            row_errors.append('Correct answer must be A, B, C, or D')
        try:
            record['marks'] = float(record['marks'])
            if record['marks'] < 0:
                raise ValueError
        except (TypeError, ValueError):
            row_errors.append('Marks must be a non-negative number')
            record['marks'] = 1.0

        record['row_number'] = row_number
        record['valid'] = not row_errors
        record['errors'] = row_errors
        records.append(record)
        if row_errors:
            errors.append({'row': row_number, 'errors': row_errors})

    return {
        'success': True,
        'headers': headers,
        'mapping': {key: value for key, value in mapping.items()},
        'detected_mapping': detect_columns(headers),
        'needs_mapping': not all(field in mapping for field in ('question_text', 'option_a', 'option_b', 'option_c', 'option_d', 'correct_answer')),
        'records': records,
        'valid_count': sum(1 for record in records if record['valid']),
        'invalid_count': sum(1 for record in records if not record['valid']),
        'errors': errors,
    }
