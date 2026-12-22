from uuid import uuid4

from django.db import models


class PrivateFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4)
    owner_id = models.UUIDField(db_index=True)
    sha256 = models.CharField(max_length=64)
    size = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True)

    purged_at = models.DateTimeField(null=True)
    attempted_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"], condition=models.Q(purged_at__isnull=True),
                         name="vault_expiry"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(purged_at__isnull=True) | models.Q(revoked_at__isnull=False),
                                   name="purged_requires_revocation"),
            models.CheckConstraint(
                condition=models.Q(sha256__regex=r"^[a-f0-9]{64}$"), name="private_sha256_hex"
            ),
        ]
