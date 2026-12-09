def jmm_teacher_data(index=1, **changes):
    data = {
        'jmm_teacher_id': f'T-SC-{index:04d}',
        'jmm_first_name': 'Sample', 'jmm_middle_name': '', 'jmm_last_name': f'Teacher {index}',
        'jmm_age': 35, 'jmm_email': f'teacher{index}@example.com',
        'jmm_department': 'Information Technology',
        'jmm_address': '123 Faculty Street, Manila',
    }
    data.update(changes)
    return data
