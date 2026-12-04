from django import forms
from django.db import transaction

import re

from .models import Answer, Question, Tag
from .voting import set_vote

class QuestionForm(forms.ModelForm):
    tags = forms.CharField(label="Теги", required=False, max_length=100, help_text="Через запятую, не больше 3 тегов.")
    class Meta:
        model = Question
        fields = ("title", "text", "tags")
        widgets = {
            "text": forms.Textarea(attrs={"rows": 10}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean_tags(self):
        raw_tags = self.cleaned_data.get("tags", "")
        seen = set()
        result = []
        for tag in raw_tags.split(","):
            tag = tag.strip().lower()
            if not tag:
                continue
            if tag in seen:
                continue
            if len(tag) > 50:
                raise forms.ValidationError(f"Тег '{tag}' длиннее 50 символов")
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tag):
                raise forms.ValidationError(
                    f"Тег '{tag}' содержит недопустимые символы "
                    "Разрешены латиница, цифры и дефис (не в начале/конце и не подряд)"
                )
            seen.add(tag)
            result.append(tag)

        if len(result) > 3:
            raise forms.ValidationError("Не больше 3 уникальных тегов")

        return result

    @transaction.atomic
    def save(self, author):
        question = super().save(commit=False)
        question.author = author
        question.save()

        tag_objs = []
        for name in self.cleaned_data.get("tags", []):
            tag, created = Tag.objects.get_or_create(
                name=name,
                defaults={"slug": name},
            )
            tag_objs.append(tag)

        question.tags.set(tag_objs)
        return question


class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ("text",)
        widgets = {
            "text": forms.Textarea(attrs={
                "rows": 6,
                "class": "form-control answer-form__textarea",
                "placeholder": "Напишите ваш ответ...",
                "aria-describedby": "answer-help",
            }),
        }

    def save(self, author, question):
        answer = super().save(commit=False)
        answer.author = author
        answer.question = question
        answer.save()
        return answer


class QuestionVoteForm(forms.Form):
    value = forms.TypedChoiceField(
        choices=((1, "Лайк"), (-1, "Дизлайк"), (0, "Снять оценку")),
        coerce=int,
    )

    def __init__(self, *args, user, question, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.question = question

    def save(self):
        return set_vote(self.question, self.user, self.cleaned_data["value"])


class CorrectAnswerForm(forms.Form):
    answer_id = forms.IntegerField(min_value=1)

    def __init__(self, *args, user, question, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.question = question

    def clean(self):
        cleaned_data = super().clean()
        if not self.user.is_authenticated or self.question.author_id != self.user.pk:
            raise forms.ValidationError("Только автор вопроса может выбирать правильный ответ.")
        answer_id = cleaned_data.get("answer_id")
        if answer_id is not None:
            answer = Answer.objects.filter(pk=answer_id, question=self.question).first()
            if answer is None:
                raise forms.ValidationError("Ответ не найден в этом вопросе.")
            cleaned_data["answer"] = answer
        return cleaned_data

    @transaction.atomic
    def save(self):
        question = Question.objects.select_for_update().get(pk=self.question.pk)
        if not self.user.is_authenticated or question.author_id != self.user.pk:
            raise forms.ValidationError("Только автор вопроса может выбирать правильный ответ.")
        answer = Answer.objects.filter(
            pk=self.cleaned_data["answer_id"], question=question,
        ).first()
        if answer is None:
            raise forms.ValidationError("Ответ не найден в этом вопросе.")
        is_correct = not answer.is_correct
        Answer.objects.filter(question=question, is_correct=True).update(is_correct=False)
        answer.is_correct = is_correct
        if is_correct:
            answer.save(update_fields=["is_correct"])
        return answer


class AnswerVoteForm(forms.Form):
    value = forms.TypedChoiceField(
        choices=((1, "Лайк"), (-1, "Дизлайк"), (0, "Снять оценку")),
        coerce=int,
    )

    def __init__(self, *args, user, answer, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.answer = answer

    def save(self):
        return set_vote(self.answer, self.user, self.cleaned_data["value"])
