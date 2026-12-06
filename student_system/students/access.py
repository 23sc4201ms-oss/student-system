def campus_access(request):
    """The record workspace is open and does not require an account."""
    return {
        'can_manage_students': True,
        'can_manage_catalogs': True,
        'can_delete_records': True,
    }
