from calendar import c

from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.db.models import Count
from django.conf import settings
from django.contrib.postgres.search import SearchQuery, SearchVector
from django.views.decorators.http import require_GET

from .models import Answer, Question, Tag
from .forms import AnswerForm, AnswerVoteForm, CorrectAnswerForm, QuestionForm, QuestionVoteForm

from .pagination import paginate, QUESTIONS_PER_PAGE, ANSWERS_PER_PAGE


def correct_answer(request, question_id):
    if request.method != "POST":
        response = JsonResponse({"error": "Разрешён только метод POST."}, status=405)
        response["Allow"] = "POST"
        return response
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Войдите, чтобы выбрать правильный ответ."}, status=401)
    question = Question.objects.filter(pk=question_id).first()
    if question is None:
        return JsonResponse({"error": "Вопрос не найден."}, status=404)
    form = CorrectAnswerForm(request.POST, user=request.user, question=question)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    try:
        answer = form.save()
    except Question.DoesNotExist:
        return JsonResponse({"error": "Вопрос не найден."}, status=404)
    return JsonResponse({"answer_id": answer.pk, "is_correct": answer.is_correct})


def question_vote(request, question_id):
    if request.method != "POST":
        response = JsonResponse({"error": "Разрешён только метод POST."}, status=405)
        response["Allow"] = "POST"
        return response
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Войдите, чтобы голосовать."}, status=401)
    question = Question.objects.filter(pk=question_id).first()
    if question is None:
        return JsonResponse({"error": "Вопрос не найден."}, status=404)
    form = QuestionVoteForm(request.POST, user=request.user, question=question)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    try:
        question = form.save()
    except Question.DoesNotExist:
        return JsonResponse({"error": "Вопрос не найден."}, status=404)
    return JsonResponse({
        "rating": question.rating,
        "vote_state": {-1: "disliked", 0: "", 1: "liked"}[form.cleaned_data["value"]],
    })

def answer_vote(request, answer_id):
    if request.method != "POST":
        response = JsonResponse({"error": "Разрешён только метод POST."}, status=405)
        response["Allow"] = "POST"
        return response
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Войдите, чтобы голосовать."}, status=401)
    answer = Answer.objects.filter(pk=answer_id).first()
    if answer is None:
        return JsonResponse({"error": "Ответ не найден."}, status=404)
    form = AnswerVoteForm(request.POST, user=request.user, answer=answer)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    try:
        answer = form.save()
    except ValidationError as error:
        form.add_error(None, error)
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    except Answer.DoesNotExist:
        return JsonResponse({"error": "Ответ не найден."}, status=404)
    return JsonResponse({
        "rating": answer.rating,
        "vote_state": {-1: "disliked", 0: "", 1: "liked"}[form.cleaned_data["value"]],
    })


@login_required
def ask(request):
    if request.method == "POST":
        form = QuestionForm(
            request.POST,
        )
        if form.is_valid():
            question = form.save(author=request.user)
            return redirect(question)
    else:
        form = QuestionForm()

    return render(
        request,
        "questions/ask.html",
        {"title": "Задать вопрос", "form": form},
    )

def _render_list(request, template_name, title, queryset, per_page):
    page = paginate(queryset.with_user_vote(request.user), request, per_page)
    add_answer_counts(page)

    return render(request, template_name, {
        "title": title,
        "questions": page,
        "page_obj": page,
    })

def add_answer_counts(page):
    questions = list(page.object_list)
    question_ids = [question.pk for question in questions]

    answer_counts = Answer.objects.filter(question_id__in= question_ids).values("question_id").annotate(total=Count("id"))

    counts = {
        row["question_id"]: row["total"]
        for row in answer_counts
    }

    for question in questions:
        question.answers_count = counts.get(question.pk, 0)

    page.object_list = questions

def index(request):
    questions = Question.objects.new().with_card_data()
    return _render_list(request, "questions/index.html", "Новые вопросы", questions, QUESTIONS_PER_PAGE)


def hot(request):
    questions = Question.objects.best().with_card_data()
    return _render_list(request, "questions/hot.html", "Горячие вопросы", questions, QUESTIONS_PER_PAGE)


def tag(request, tag_slug):
    selected_tag = get_object_or_404(Tag, slug=tag_slug)
    questions = Question.objects.by_tag(selected_tag.slug).best().with_card_data()
    return _render_list(
        request, "questions/tag.html", f"Вопросы по тегу {selected_tag.name}", questions, QUESTIONS_PER_PAGE,
    )

import jwt
import time

def get_connection_token(user):
    return jwt.encode({"sub": str(user.id), "exp": int(time.time()) + 10*60}, settings.CENTRIFUGO_HMAC_SECRET, algorithm="HS256")

#def get_subscription_token(user):
#    return jwt.encode({"sub": str(user.id), "exp": int(time.time()) + 10*60}, settings.CENTRIFUGO_HMAC_SECRET, algorithm="HS256")

from .tasks import send_answer_to_cent, send_answer_to_mail

def detail(request, question_id):
    question = get_object_or_404(Question.objects.with_card_data().with_user_vote(request.user), pk=question_id)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect_to_login(question.get_absolute_url())
        form = AnswerForm(request.POST)
        if form.is_valid():            
            answer = form.save(author=request.user, question=question)
            send_answer_to_cent.delay(answer.pk)
            send_answer_to_mail.delay(answer.pk)
            return redirect(answer)
    else:
        form = AnswerForm()
    page = paginate(Answer.objects.for_question(question.pk).ordered().with_author().with_user_vote(request.user), request, ANSWERS_PER_PAGE)
    return render(request, "questions/question.html", {
        "title": question.title,
        "question": question,
        "answers": page,
        "answers_count": page.paginator.count,
        "page_obj": page,
        "form": form,
        "connection_token": get_connection_token(request.user),
    })

@require_GET
def search(request):
    query = request.GET.get("q", "").strip()

    if len(query) < 2:
        return JsonResponse({"results": []})

    vector = SearchVector("title", "text", config="russian")
    search_query = SearchQuery(query, config="russian")

    questions = (
        Question.objects.alias(search=vector)
        .filter(search=search_query)
        .order_by("-rating", "id")[:8]
    )

    return JsonResponse({
        "results": [
            {
                "title": question.title,
                "url": question.get_absolute_url(),
            }
            for question in questions
        ],
    })