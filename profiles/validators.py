from django.core.exceptions import ValidationError

MAX_UPLOAD_SIZE_MB = 5
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024


def validate_image_size(file):

    if file.size > MAX_UPLOAD_SIZE_BYTES:

        raise ValidationError(
            f"Image file too large. Maximum size is "
            f"{MAX_UPLOAD_SIZE_MB}MB."
        )