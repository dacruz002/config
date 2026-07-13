from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="esla_about"),
    path("services/", views.service, name="esla_service"),
    path("appointment/", views.appointment, name="esla_appointment"),
    path("contact/", views.contact, name="esla_contact"),
    path("faq/", views.faq, name="esla_faq"),
    path("gallery/", views.gallery, name="esla_gallery"),
    path("blog/", views.blog, name="esla_blog"),
    path("testimonial/", views.testimonial, name="esla_testimonial"),
    path("team/", views.team, name="esla_team"),
    path("services/mentoring/", views.mentoring, name="esla_mentoring"),
    path("services/educational/", views.educational, name="esla_educational"),
    path("services/parenting/", views.parenting, name="esla_parenting"),
    path("services/psychotherapy/", views.psychotherapy, name="esla_psychotherapy"),
    path("features/", views.feature, name="esla_feature"),
]