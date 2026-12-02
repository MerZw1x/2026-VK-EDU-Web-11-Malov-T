from django.db import models, transaction


def adjust_rating(model, pk, delta, *, using):
    model.objects.using(using).filter(pk=pk).update(
        rating=models.F("rating") + delta,
    )


def set_vote(target, user, value):
    model = type(target)
    using = target._state.db

    with transaction.atomic(using=using):
        target = model.objects.using(using).select_for_update().get(pk=target.pk)
        votes = target.likes.using(using).filter(user=user)

        if value == 0:
            votes.delete()
        else:
            previous = votes.values_list("value", flat=True).first()
            if previous != value:
                target.likes.db_manager(using).update_or_create(
                    user=user, defaults={"value": value},
                )
                adjust_rating(model, target.pk, value - (previous or 0), using=using)

        target.refresh_from_db(fields=["rating"])
        return target
