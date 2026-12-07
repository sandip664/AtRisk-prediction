from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length


class TeacherForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired()])
    email = StringField("Email Address", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
    role = SelectField(
        "Role",
        choices=[("teacher", "Teacher"), ("admin", "Administrator")],
        validators=[DataRequired()],
    )
    submit = SubmitField("Create Teacher")


class SectionForm(FlaskForm):
    section_name = StringField("Section Name", validators=[DataRequired()])
    subject_name = StringField("Subject Name", validators=[DataRequired()])
    academic_year = StringField("Academic Year", validators=[DataRequired()])
    teacher_id = SelectField("Assigned Teacher", coerce=int, choices=[], validators=[DataRequired()])
    submit = SubmitField("Create Section")
