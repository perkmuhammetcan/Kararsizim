from django.shortcuts import render


def poll_list(request):
    """Faz 1: geçici ana sayfa. Faz 2'de anket akışına dönüşecek."""
    return render(request, "polls/poll_list.html")
