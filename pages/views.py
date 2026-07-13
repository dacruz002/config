from django.shortcuts import render


def home(request):
    return render(request, "esla/home.html", {"active_nav": "home"})


def about(request):
    return render(request, "esla/about.html", {"active_nav": "about"})


def service(request):
    return render(request, "esla/service.html", {"active_nav": "service"})


def appointment(request):
    return render(request, "esla/appointment.html", {"active_nav": ""})


def contact(request):
    return render(request, "esla/contact.html", {"active_nav": "contact"})


def faq(request):
    return render(request, "esla/faq.html", {"active_nav": ""})


def gallery(request):
    return render(request, "esla/gallery.html", {"active_nav": ""})


def blog(request):
    return render(request, "esla/blog.html", {"active_nav": ""})


def testimonial(request):
    return render(request, "esla/testimonial.html", {"active_nav": ""})


def team(request):
    return render(request, "esla/team.html", {"active_nav": ""})


def mentoring(request):
    return render(request, "esla/mentoring.html", {"active_nav": ""})


def educational(request):
    return render(request, "esla/educational.html", {"active_nav": ""})


def parenting(request):
    return render(request, "esla/parenting.html", {"active_nav": ""})


def psychotherapy(request):
    return render(request, "esla/psychotherapy.html", {"active_nav": ""})


def feature(request):
    return render(request, "esla/feature.html", {"active_nav": ""})


def custom_404(request, exception=None):
    return render(request, "esla/404.html", {"active_nav": ""}, status=404)