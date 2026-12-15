"""Tests for the class syntax of ``extended_choices`` (``extended_choices.declarative``)."""

import pickle
import types
import unittest
from collections import OrderedDict
from copy import copy, deepcopy
from decimal import Decimal
from typing import overload

from django.conf import settings

if not settings.configured:
    settings.configure(DATABASE_ENGINE='sqlite3')

from extended_choices.choices import AutoChoices, Choices  # noqa: E402
from extended_choices.declarative import Choice, ChoicesClass, Subset  # noqa: E402
from extended_choices.helpers import ChoiceEntry  # noqa: E402

import django  # noqa: E402
from django import forms  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402
from django.db import models  # noqa: E402
from django.db.migrations.writer import MigrationWriter  # noqa: E402
from django.template import Context, Engine  # noqa: E402
from django.utils import translation  # noqa: E402
from django.utils.translation import gettext_lazy  # noqa: E402

from extended_choices.fields import NamedExtendedChoiceFormField  # noqa: E402


class STATES(ChoicesClass):
    ONLINE = Choice(1, 'Online')
    DRAFT = Choice(2, 'Draft')
    OFFLINE = Choice(3, 'Offline', icon='off')


class DeclarationTestCase(unittest.TestCase):

    def test_constants_return_the_values(self):
        internal = STATES.__dict__['_internal_choices']
        self.assertEqual(STATES.ONLINE, 1)
        self.assertEqual(STATES.ONLINE.constant, 'ONLINE')
        self.assertEqual(STATES.ONLINE.display, 'Online')
        self.assertEqual(STATES.OFFLINE.icon, 'off')
        self.assertIs(STATES.ONLINE, internal.for_constant('ONLINE').value)

    def test_entries_keep_the_declaration_order(self):
        self.assertEqual(list(STATES.__dict__['_internal_choices']),
                         [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])

    def test_attributes_are_none_without_additional_attributes(self):
        internal = STATES.__dict__['_internal_choices']
        self.assertIsNone(internal.for_constant('ONLINE').attributes)
        self.assertEqual(internal.for_constant('OFFLINE').attributes, {'icon': 'off'})

    def test_internal_choices_is_not_mutable(self):
        with self.assertRaises(RuntimeError):
            STATES.__dict__['_internal_choices'].add_choices(('X', 9, 'x'))

    def test_none_value_is_refused(self):
        with self.assertRaises(ValueError):
            Choice(None)

    def test_reserved_attribute_names_are_refused(self):
        for name in ('constant', 'choice', 'attributes', 'choice_entry', 'original_value',
                     'creator_type', '_private', 'count', 'index', 'ChoiceAttributeMixin'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Choice(1, 'x', **{name: 'y'})

    def test_choices_class_cannot_be_instantiated(self):
        with self.assertRaisesRegex(TypeError, 'cannot be instantiated'):
            STATES()

    def test_base_class_has_an_empty_internal_choices(self):
        internal = ChoicesClass.__dict__['_internal_choices']
        self.assertIsInstance(internal, Choices)
        self.assertEqual(len(internal), 0)
        self.assertIs(ChoicesClass.do_not_call_in_templates, True)
        self.assertIs(ChoicesClass.mutable, True)
        self.assertIs(ChoicesClass.dict_class, dict)
        self.assertIs(ChoicesClass.choices_class, Choices)

    def test_names_are_exported(self):
        import extended_choices
        self.assertIs(extended_choices.ChoicesClass, ChoicesClass)
        self.assertIs(extended_choices.Choice, Choice)
        self.assertIn('ChoicesClass', extended_choices.__all__)
        self.assertIn('Choice', extended_choices.__all__)


class AccessTestCase(unittest.TestCase):

    def test_iteration_length_and_membership(self):
        self.assertEqual(list(STATES), [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])
        self.assertEqual(len(STATES), 3)
        self.assertIn(1, STATES)
        self.assertNotIn(4, STATES)

    def test_item_access(self):
        self.assertEqual(STATES[0], (1, 'Online'))
        self.assertEqual(STATES['ONLINE'], 1)
        for key in ('MISSING', 'constants', 'for_value'):
            with self.subTest(key=key), self.assertRaises(KeyError):
                STATES[key]

    def test_bool_repr_hash_and_equality(self):
        class Empty(ChoicesClass):
            pass
        self.assertIs(bool(Empty), True)
        self.assertTrue(repr(STATES).startswith("<class '"))
        self.assertEqual(hash(STATES), hash(STATES))
        self.assertNotEqual(STATES, ((1, 'Online'), (2, 'Draft'), (3, 'Offline')))
        self.assertEqual(STATES.as_choices, [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])
        self.assertEqual(STATES.choices, ((1, 'Online'), (2, 'Draft'), (3, 'Offline')))
        self.assertNotEqual(STATES.choices, list(STATES))

    def test_properties(self):
        self.assertIsInstance(STATES.as_choices, Choices)
        self.assertIs(STATES.as_choices, STATES.__dict__['_internal_choices'])
        self.assertEqual([e.constant for e in STATES.entries], ['ONLINE', 'DRAFT', 'OFFLINE'])
        self.assertEqual(list(STATES.constants), ['ONLINE', 'DRAFT', 'OFFLINE'])
        self.assertEqual(list(STATES.values), [1, 2, 3])
        self.assertEqual(list(STATES.displays), ['Online', 'Draft', 'Offline'])
        self.assertEqual(STATES.subsets, [])

    def test_for_and_has_methods(self):
        self.assertEqual(STATES.for_constant('ONLINE').value, 1)
        self.assertEqual(STATES.for_value(2).constant, 'DRAFT')
        self.assertEqual(STATES.for_display('Offline').icon, 'off')
        self.assertTrue(STATES.has_constant('ONLINE'))
        self.assertFalse(STATES.has_constant('MISSING'))
        self.assertTrue(STATES.has_value(3))
        self.assertFalse(STATES.has_value(9))
        self.assertTrue(STATES.has_display('Draft'))
        with self.assertRaises(KeyError):
            STATES.for_value(9)

    def test_extract_subset_is_not_saved(self):
        subset = STATES.extract_subset('ONLINE', 'DRAFT')
        self.assertIsInstance(subset, Choices)
        self.assertEqual(list(subset), [(1, 'Online'), (2, 'Draft')])
        self.assertEqual(STATES.subsets, [])

    def test_copy_returns_the_class(self):
        self.assertIs(copy(STATES), STATES)
        self.assertIs(deepcopy(STATES), STATES)

    def test_base_class_api(self):
        self.assertEqual(list(ChoicesClass), [])
        self.assertEqual(len(ChoicesClass), 0)

    def test_class_methods_in_body_use_the_api(self):
        class WithMethod(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')

            @classmethod
            def first_only(cls) -> Choices:
                return cls.extract_subset('A')

            @classmethod
            def first_value(cls) -> int:
                return cls.A
        self.assertEqual(list(WithMethod.first_only()), [(1, 'a')])
        self.assertEqual(WithMethod.first_value(), 1)


def upper(constant: str) -> str:
    return constant.upper()


class ConfigurationTestCase(unittest.TestCase):

    def test_automatic_values_and_displays(self):
        class Auto(ChoicesClass):
            CHAOTIC_GOOD = Choice()
            BAD = Choice(10)
            GOOD = Choice(display='Yeah')
        self.assertEqual(Auto.CHAOTIC_GOOD, 'chaotic_good')
        self.assertEqual(Auto.for_constant('CHAOTIC_GOOD').display, 'Chaotic good')
        self.assertEqual(Auto.for_constant('BAD').display, 'Bad')
        self.assertEqual(Auto.GOOD, 'good')
        self.assertEqual(Auto.for_constant('GOOD').display, 'Yeah')

    def test_custom_transforms_are_used_and_inherited(self):
        class Custom(ChoicesClass):
            value_transform = staticmethod(upper)

            @staticmethod
            def display_transform(constant: str) -> str:
                return constant.title()

            FOO_BAR = Choice()

        class Child(Custom):
            BAZ = Choice()
        self.assertEqual(Custom.FOO_BAR, 'FOO_BAR')
        self.assertEqual(Custom.for_constant('FOO_BAR').display, 'Foo_Bar')
        self.assertEqual(Child.BAZ, 'BAZ')

    def test_dict_class(self):
        class Ordered(ChoicesClass):
            dict_class = OrderedDict
            A = Choice(1, 'a')
        for mapping in (Ordered.constants, Ordered.values, Ordered.displays):
            self.assertIsInstance(mapping, OrderedDict)
        self.assertIs(type(STATES.constants), dict)

    def test_choices_class(self):
        class MyEntry(ChoiceEntry):
            pass

        class MyChoices(Choices):
            ChoiceEntryClass = MyEntry

        class Custom(ChoicesClass):
            choices_class = MyChoices
            A = Choice(1, 'a')
        self.assertIsInstance(Custom.as_choices, MyChoices)
        self.assertIsInstance(Custom.for_constant('A'), MyEntry)

    def test_auto_choices_as_choices_class_keeps_the_given_values(self):
        class WithAuto(ChoicesClass):
            choices_class = AutoChoices
            A = Choice(1, 'x')
            B = Choice()
        self.assertEqual(WithAuto.A, 1)
        self.assertEqual(WithAuto.for_constant('A').display, 'x')
        self.assertEqual(WithAuto.B, 'b')
        self.assertIs(type(WithAuto.constants), dict)

    def test_value_that_cannot_be_subclassed(self):
        with self.assertRaises(TypeError):
            class Bad(ChoicesClass):
                A = Choice(False)

    def test_display_that_is_not_hashable(self):
        with self.assertRaises(TypeError):
            class Bad(ChoicesClass):
                A = Choice(1, {'a': 1})

    def test_attribute_that_cannot_be_set(self):
        with self.assertRaises(ValueError):
            class Bad(ChoicesClass):
                A = Choice(1, 'a', real=2)

    def test_method_names_as_attributes_hide_the_methods(self):
        class Hiding(ChoicesClass):
            A = Choice('a', 'A', upper='x')
        self.assertEqual(Hiding.A.upper, 'x')

    def test_non_ascii_names_and_other_value_types(self):
        class Various(ChoicesClass):
            ÉTÉ = Choice(1.5, 'Été')
            PRIX = Choice(Decimal('2.5'), 'Prix')
        self.assertEqual(Various.ÉTÉ, 1.5)
        self.assertIsInstance(Various.ÉTÉ, float)
        self.assertEqual(Various.for_constant('ÉTÉ').display, 'Été')
        self.assertEqual(Various.PRIX, Decimal('2.5'))
        self.assertEqual(Various.for_value(Decimal('2.5')).constant, 'PRIX')


class WITH_SUBSETS(ChoicesClass):
    ONLINE = Choice(1, 'Online')
    DRAFT = Choice(2, 'Draft')
    OFFLINE = Choice(3, 'Offline')
    NOT_ONLINE = Subset(DRAFT, OFFLINE)
    BY_NAME = Subset('OFFLINE', 'ONLINE')


PLAIN = Choices(('A', 1, 'a'))
PLAIN_OTHER_VALUE = Choices(('A', 5, 'a'))


class SubsetTestCase(unittest.TestCase):

    def test_subsets_are_choices(self):
        self.assertIsInstance(WITH_SUBSETS.NOT_ONLINE, Choices)
        self.assertEqual(list(WITH_SUBSETS.NOT_ONLINE), [(2, 'Draft'), (3, 'Offline')])
        self.assertEqual(list(WITH_SUBSETS.BY_NAME), [(3, 'Offline'), (1, 'Online')])
        self.assertEqual(WITH_SUBSETS.subsets, ['NOT_ONLINE', 'BY_NAME'])
        self.assertIs(WITH_SUBSETS['NOT_ONLINE'], WITH_SUBSETS.NOT_ONLINE)
        self.assertIs(WITH_SUBSETS.NOT_ONLINE.entries[0], WITH_SUBSETS.for_constant('DRAFT'))

    def test_subsets_are_not_mutable(self):
        with self.assertRaises(RuntimeError):
            WITH_SUBSETS.NOT_ONLINE.add_choices(('X', 9, 'x'))

    def test_arguments_from_wrapped_values_and_constants(self):
        class FromWrappers(ChoicesClass):
            A = Choice(1, 'a')
            BY_VALUE = Subset(PLAIN.A)
            BY_CONSTANT = Subset(PLAIN.for_constant('A').constant)
            BY_CONSTANTS = Subset(*PLAIN.constants)
        for name in ('BY_VALUE', 'BY_CONSTANT', 'BY_CONSTANTS'):
            self.assertEqual(list(getattr(FromWrappers, name)), [(1, 'a')])

    def test_wrong_arguments(self):
        cases = [
            (TypeError, lambda: Subset(PLAIN.A.display)),       # a display
            (ValueError, lambda: Subset(PLAIN_OTHER_VALUE.A)),  # another value
            (ValueError, lambda: Subset('MISSING')),            # unknown constant
            (TypeError, lambda: Subset(1.5)),                   # wrong type
        ]
        for exception, make_subset in cases:
            with self.subTest(exception=exception), self.assertRaises(exception):
                types.new_class('Bad', (ChoicesClass,), exec_body=lambda ns: ns.update(
                    A=Choice(1, 'a'), S=make_subset()))

    def test_choice_of_another_class(self):
        other = Choice(9, 'nine')

        class Other(ChoicesClass):
            A = other
        with self.assertRaises(ValueError):
            class Bad(ChoicesClass):
                A = Choice(1, 'a')
                S = Subset(other)

    def test_names_are_exported(self):
        import extended_choices
        self.assertIs(extended_choices.Subset, Subset)
        self.assertIn('Subset', extended_choices.__all__)


def make_class(namespace: dict, bases=(ChoicesClass,), name='Generated'):
    """Create a choices class with ``__prepare__`` (``types.new_class``), one item at a time."""
    def exec_body(ns):
        for key, value in namespace.items():
            ns[key] = value
    return types.new_class(name, bases, exec_body=exec_body)


class ValidationTestCase(unittest.TestCase):

    def test_class_keyword_arguments_are_refused(self):
        with self.assertRaises(TypeError):
            types.new_class('Bad', (ChoicesClass,), {'dict_class': OrderedDict})

    def test_invalid_names_are_refused(self):
        for name in ('not valid', 'class', '1A', '__X__'):
            for obj in (Choice(1, 'a'), Subset()):
                with self.subTest(name=name, obj=obj), self.assertRaises(ValueError):
                    make_class({name: obj})

    def test_mangled_names_are_refused(self):
        with self.assertRaises(ValueError):
            class Mangled(ChoicesClass):
                __X = Choice(1, 'a')
        with self.assertRaises(ValueError):
            class __Odd(ChoicesClass):
                __X = Choice(1, 'a')

    def test_single_leading_underscore_is_accepted(self):
        class _Private(ChoicesClass):
            _X = Choice(1, 'a')
        self.assertEqual(_Private._X, 1)
        self.assertEqual(_Private.constants['_X'].display, 'a')

    def test_names_of_base_attributes_are_refused(self):
        class Mixin:
            def helper(self):
                return 'helper'
        names = ('choices', 'values', 'entries', 'as_choices', 'mro', 'for_value',
                 'do_not_call_in_templates', 'dict_class', 'mutable', 'choices_class',
                 'display_transform', 'value_transform', '_internal_choices')
        for name in names:
            with self.subTest(name=name), self.assertRaises(ValueError):
                make_class({name: Choice(1, 'a')})
        with self.assertRaises(ValueError):
            make_class({'helper': Choice(1, 'a')}, bases=(ChoicesClass, Mixin))

    def test_names_of_the_internal_choices_are_refused(self):
        for name in ('index', 'count', 'ChoiceEntryClass', '_mutable'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'is an attribute of the choices_class'):
                make_class({name: Choice(1, 'a')})

    def test_normal_base_that_holds_a_choice(self):
        class Normal:
            X = Choice(1, 'x')

        class Child(ChoicesClass, Normal):
            A = Choice(2, 'a')
        self.assertEqual(Child.A, 2)
        with self.assertRaises(AttributeError):
            Child.X
        with self.assertRaises(TypeError):
            class Reusing(ChoicesClass, Normal):
                X = Choice(3, 'x')

    def test_other_body_attributes(self):
        for name in ('choices', 'as_choices', '_internal_choices'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                make_class({name: 5})

        class Overrides(ChoicesClass):
            """Methods and configuration can be overridden."""
            mutable = False
            A = Choice(1, 'a')

            @classmethod
            def for_value(cls, value):
                return 'overridden'
        self.assertEqual(Overrides.for_value(1), 'overridden')
        self.assertEqual(Overrides.for_constant('A').value, 1)

    def test_double_assignment(self):
        def body_choice_then_choice(ns):
            ns['A'] = Choice(1, 'a')
            ns['A'] = Choice(2, 'b')

        def body_choice_then_value(ns):
            ns['A'] = Choice(1, 'a')
            ns['A'] = 5

        def body_value_then_choice(ns):
            ns['A'] = 5
            ns['A'] = Choice(1, 'a')

        def body_subset_then_subset(ns):
            ns['A'] = Choice(1, 'a')
            ns['S'] = Subset('A')
            ns['S'] = Subset('A')
        for body in (body_choice_then_choice, body_choice_then_value, body_value_then_choice,
                     body_subset_then_subset):
            with self.subTest(body=body), self.assertRaises(ValueError):
                types.new_class('Bad', (ChoicesClass,), exec_body=body)

        class WithOverloads(ChoicesClass):
            A = Choice(1, 'a')
            for _i in range(2):
                pass

            @overload
            @classmethod
            def f(cls, x: int) -> int: ...
            @overload
            @classmethod
            def f(cls, x: str) -> str: ...

            @classmethod
            def f(cls, x):
                return x
        self.assertEqual(WithOverloads.f(3), 3)

    def test_same_object_twice_in_a_body(self):
        choice = Choice(1, 'a')
        with self.assertRaises(ValueError):
            make_class({'A': choice, 'B': choice})

    def test_metaclass_property_is_checked_before_the_same_object(self):
        choice = Choice(1, 'a')
        with self.assertRaisesRegex(ValueError, 'is a property of the metaclass'):
            make_class({'A': choice, 'B': choice, 'choices': 5})

    def test_subset_arguments_are_resolved_before_the_entries(self):
        with self.assertRaises(TypeError):
            make_class({'A': Choice(1, 'a'), 'B': Choice(1, 'b'), 'S': Subset(3.5)})

    def test_choice_reused_in_another_class(self):
        choice = Choice(1, 'a')

        class First(ChoicesClass):
            X = choice
        with self.assertRaises(ValueError):
            class Second(ChoicesClass):
                Y = choice
        self.assertEqual(First.X, 1)
        self.assertEqual(choice.constant, 'X')

    def test_owners_are_reset_after_a_failed_creation(self):
        choice = Choice(1, 'a')
        with self.assertRaises(ValueError):
            class Bad(ChoicesClass):
                X = choice
                Y = Choice(1, 'duplicate value')

        class Good(ChoicesClass):
            X = choice
        self.assertEqual(Good.X, 1)

    def test_owners_are_reset_after_a_failure_in_init_subclass(self):
        class Failing(ChoicesClass):
            def __init_subclass__(cls, **kwargs):
                super().__init_subclass__(**kwargs)
                raise LookupError('boom')
        choice = Choice(1, 'a')
        with self.assertRaises(LookupError):
            class Child(Failing):
                X = choice
        self.assertIsNone(choice.owner)

        class Good(ChoicesClass):
            X = choice
        self.assertEqual(Good.X, 1)

    def test_api_is_not_ready_during_init_subclass(self):
        seen = {}

        class Base(ChoicesClass):
            def __init_subclass__(cls, **kwargs):
                super().__init_subclass__(**kwargs)
                try:
                    list(cls)
                except RuntimeError as error:
                    seen['error'] = str(error)

        class Child(Base):
            A = Choice(1, 'a')
        self.assertIn('is not ready', seen['error'])
        self.assertEqual(Child.A, 1)

    def test_descriptors_in_a_normal_class(self):
        class Normal:
            X = Choice(1, 'a')
            S = Subset()
        with self.assertRaises(TypeError):
            Normal.X
        with self.assertRaises(TypeError):
            Normal.S


class PARENT(ChoicesClass):
    A = Choice(1, 'a', icon='i')
    B = Choice(2, 'b')
    S = Subset(A)


class InheritanceTestCase(unittest.TestCase):

    def test_child_copies_the_parent(self):
        class Child(PARENT):
            C = Choice(3, 'c')
        self.assertEqual(list(Child), [(1, 'a'), (2, 'b'), (3, 'c')])
        self.assertEqual(Child.A, 1)
        self.assertEqual(Child.A.icon, 'i')
        self.assertEqual(list(Child.S), [(1, 'a')])
        self.assertEqual(Child.subsets, ['S'])
        self.assertIsNot(Child.for_constant('A'), PARENT.for_constant('A'))
        self.assertEqual(Child.for_constant('A'), PARENT.for_constant('A'))
        self.assertEqual(len(PARENT), 2)
        self.assertIs(type(Child.A.original_value), int)

    def test_child_configuration_applies_to_its_body_only(self):
        class Parent(ChoicesClass):
            X = Choice()

        class Child(Parent):
            value_transform = staticmethod(upper)
            dict_class = OrderedDict
            Y = Choice()
        self.assertEqual(Child.X, 'x')
        self.assertEqual(Child.Y, 'Y')
        self.assertIsInstance(Child.constants, OrderedDict)
        self.assertEqual(list(Child.constants), ['X', 'Y'])

    def test_redeclarations(self):
        refused = [{'A': Choice(9, 'z')}, {'S': Choice(9, 'z')}, {'A': Subset('B')},
                   {'A': 5}, {'S': 5}]
        for namespace in refused:
            with self.subTest(namespace=namespace), self.assertRaises(ValueError):
                make_class(namespace, bases=(PARENT,))
        with self.assertRaisesRegex(ValueError, 'already defined in a parent class'):
            make_class({'A': Choice(9, 'z')}, bases=(PARENT,))

        class Child(PARENT):
            C = Choice(3, 'c')
            NEW = Subset(C)
            S = Subset('A', C)
        self.assertEqual(list(Child.S), [(1, 'a'), (3, 'c')])
        self.assertEqual(Child.subsets, ['S', 'NEW'])
        self.assertEqual(list(PARENT.S), [(1, 'a')])

    def test_subset_of_inherited_choices(self):
        class Child(PARENT):
            C = Choice(3, 'c')
            WITH_PARENT = Subset(PARENT.B, 'A', C)
        self.assertEqual(list(Child.WITH_PARENT), [(2, 'b'), (1, 'a'), (3, 'c')])

    def test_duplicate_value_with_the_parent(self):
        with self.assertRaises(ValueError):
            class Child(PARENT):
                Z = Choice(1, 'z')

    def test_multiple_inheritance_and_diamond(self):
        class Top(ChoicesClass):
            A = Choice(1, 'a')
            S = Subset(A)

        class Left(Top):
            B = Choice(2, 'b')

        class Right(Top):
            C = Choice(3, 'c')

        class Bottom(Left, Right):
            D = Choice(4, 'd')
        self.assertEqual(list(Bottom), [(1, 'a'), (2, 'b'), (3, 'c'), (4, 'd')])
        self.assertEqual(Bottom.subsets, ['S'])

    def test_conflicts_between_parents(self):
        class P1(ChoicesClass):
            A = Choice(1, 'a')
            S = Subset(A)

        class P2(ChoicesClass):
            A = Choice(9, 'a')

        class P3(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')
            S = Subset(B)

        class P4(ChoicesClass):
            S = Choice(7, 's')

        class P5(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')
            S = Subset(B, A)

        class P6(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')
            S = Subset(A, B)
        with self.assertRaises(ValueError):
            class X5(P5, P6):
                pass

        class P7(ChoicesClass):
            A = Choice(1, 'other')

        class P8(ChoicesClass):
            A = Choice(1, 'a', icon='x')
        for other_parent in (P7, P8):
            with self.subTest(other_parent=other_parent), self.assertRaises(ValueError):
                make_class({}, bases=(P1, other_parent))
        with self.assertRaises(ValueError):
            class X1(P1, P2):
                pass
        with self.assertRaises(ValueError):
            class X2(P1, P3):
                pass

        class X3(P1, P3):
            NEW = Subset('A')
            S = Subset('A', 'B')
        self.assertEqual(list(X3.S), [(1, 'a'), (2, 'b')])
        self.assertEqual(X3.subsets, ['S', 'NEW'])  # the replaced subset keeps its inherited position
        with self.assertRaisesRegex(ValueError, 'subset in the parent class P1 and a constant in the parent class P4'):
            class X4(P1, P4):
                pass

    def test_inherited_names_hidden_by_another_base(self):
        class Mixin:
            X = 'attr'

        class Base(ChoicesClass):
            X = Choice(1, 'x')
        with self.assertRaises(ValueError):
            class Hidden(Mixin, Base):
                pass

        class NotHidden(Base, Mixin):
            pass
        self.assertEqual(NotHidden.X, 1)

    def test_names_of_a_new_choices_class_are_checked_for_inherited_names(self):
        class WithMethodB(Choices):
            def B(self):
                return 'method'
        with self.assertRaisesRegex(ValueError, 'is an attribute of the choices_class'):
            class Child(PARENT):
                choices_class = WithMethodB

    def test_immutable_parent(self):
        class Frozen(ChoicesClass):
            mutable = False
            A = Choice(1, 'a')

        class Sub(Frozen):
            B = Choice(2, 'b')
        self.assertEqual(list(Sub), [(1, 'a'), (2, 'b')])
        self.assertIs(Sub.mutable, False)

    def test_empty_base_with_configuration(self):
        class Base(ChoicesClass):
            display_transform = staticmethod(upper)

        class Used(Base):
            FOO = Choice(1)
        self.assertEqual(Used.for_constant('FOO').display, 'FOO')

    def test_class_methods_in_body_work_on_subclasses(self):
        class Base(ChoicesClass):
            A = Choice(1, 'a')

            @classmethod
            def without_first(cls) -> Choices:
                return cls.extract_subset(*[c for c in cls.constants if c != 'A'])

        class Child(Base):
            B = Choice(2, 'b')
        self.assertEqual(list(Child.without_first()), [(2, 'b')])


def simple_class(**config):
    return make_class({'A': Choice(1, 'a'), **config})


class AddChoicesTestCase(unittest.TestCase):

    def test_add_choices(self):
        cls = simple_class()
        cls.add_choices(B=Choice(2, 'b'), C=Choice())
        self.assertEqual(list(cls), [(1, 'a'), (2, 'b'), ('c', 'C')])
        self.assertEqual(cls.B, 2)
        self.assertEqual(cls.C, 'c')
        with self.assertRaises(RuntimeError):
            cls.as_choices.add_choices(('Z', 9, 'z'))

    def test_add_choices_with_a_subset(self):
        for choices_class in (Choices, AutoChoices):
            with self.subTest(choices_class=choices_class):
                cls = simple_class(choices_class=choices_class)
                cls.add_choices('NEW', B=Choice(2, 'b'))
                self.assertEqual(list(cls.NEW), [(2, 'b')])
                self.assertEqual(cls.subsets, ['NEW'])
                self.assertEqual(list(cls.constants), ['A', 'B'])
                self.assertIs(cls['NEW'], cls.NEW)

    def test_subset_name_is_positional_only(self):
        cls = simple_class()
        cls.add_choices(subset_name=Choice(2, 'b'))
        self.assertEqual(cls.subset_name, 2)
        self.assertEqual(cls.subsets, [])

    def test_mutable_is_read_at_each_call(self):
        cls = simple_class()
        cls.mutable = False
        with self.assertRaises(RuntimeError):
            cls.add_choices(B=Choice(2, 'b'))
        with self.assertRaises(RuntimeError):  # step 2 comes before step 3
            cls.add_choices(B=('B', 2, 'b'))

    def test_add_choices_uses_the_current_transforms(self):
        cls = simple_class()
        cls.value_transform = staticmethod(upper)
        cls.dict_class = OrderedDict  # read only at class creation: no effect

        class OtherEntry(ChoiceEntry):
            pass

        class OtherChoices(Choices):
            ChoiceEntryClass = OtherEntry
        cls.choices_class = OtherChoices  # read only at class creation: no effect
        cls.add_choices(FOO=Choice())
        self.assertEqual(cls.FOO, 'FOO')
        self.assertIs(type(cls.constants), dict)
        self.assertIs(type(cls.for_constant('FOO')), ChoiceEntry)

    def test_refused_calls(self):
        with self.assertRaisesRegex(TypeError, 'cannot be called on ChoicesClass itself'):
            ChoicesClass.add_choices(X=Choice(1))
        with self.assertRaises(RuntimeError):
            simple_class(mutable=False).add_choices(B=Choice(2))
        with self.assertRaises(TypeError):
            simple_class().add_choices(B=('B', 2, 'b'))
        owned = make_class({'Z': Choice(7, 'z')}).__dict__['Z']  # a value that is new in cls
        refused = [
            ((), {'mutable': Choice(2)}),
            ((), {'as_choices': Choice(2)}),
            ((), {'mro': Choice(2)}),
            ((), {'do_not_call_in_templates': Choice(2)}),
            ((), {'add_choices': Choice(2)}),
            (('mutable',), {'B': Choice(2)}),
            (('as_choices',), {'B': Choice(2)}),
            (('add_choices',), {'B': Choice(2)}),
            (('class',), {'B': Choice(2)}),
            ((), {'__X': Choice(2)}),
            ((), {'not valid': Choice(2)}),
            ((), {'A': Choice(5)}),
            ((), {'for_value': Choice(5)}),
            ((), {'choices': Choice(5)}),
            ((), {'count': Choice(5)}),
            (('index',), {'B': Choice(2)}),
            (('B',), {'B': Choice(2)}),
            ((), {'B': owned}),
        ]
        for args, kwargs in refused:
            with self.subTest(args=args, kwargs=kwargs):
                cls = simple_class()
                with self.assertRaises(ValueError):
                    cls.add_choices(*args, **kwargs)
                self.assertEqual(list(cls), [(1, 'a')])
                self.assertEqual(cls.subsets, [])
        same = Choice()
        with self.assertRaises(ValueError):
            simple_class().add_choices(X=same, Y=same)

    def test_add_choices_is_atomic(self):
        failing = [
            ((), {'B': Choice(2, 'b'), 'C': Choice(1, 'c')}),     # existing value
            (('NEW',), {'B': Choice(2, 'b'), 'C': Choice(1)}),     # with a subset name
            ((), {'B': Choice(2, 'b'), 'C': Choice(False)}),       # bool value
            ((), {'B': Choice(2, 'b'), 'C': Choice(3, {'a': 1})}),  # display not hashable
            ((), {'B': Choice(2, 'b'), 'C': Choice(3, 'c', real=1)}),  # attribute not settable
        ]
        for args, kwargs in failing:
            with self.subTest(args=args, kwargs=kwargs):
                cls = simple_class()
                with self.assertRaises((ValueError, TypeError)):
                    cls.add_choices(*args, **kwargs)
                self.assertEqual(list(cls), [(1, 'a')])
                self.assertEqual(cls.subsets, [])
                self.assertFalse(hasattr(cls, 'B'))
                with self.assertRaises(RuntimeError):  # the internal instance is locked again
                    cls.as_choices.add_choices(('Z', 9, 'z'))
                cls.add_choices(B=Choice(2, 'b'))
                self.assertEqual(cls.B, 2)

    def test_add_subset(self):
        cls = simple_class()
        cls.add_choices(B=Choice(2, 'b'))
        cls.add_subset('ONLY_B', ['B'])
        self.assertEqual(list(cls.ONLY_B), [(2, 'b')])
        self.assertEqual(cls.subsets, ['ONLY_B'])
        with self.assertRaises(TypeError):
            ChoicesClass.add_subset('X', [])
        for name in ('A', 'index', 'class', '__X', 'ONLY_B', 'mutable', 'as_choices', 'add_choices'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                cls.add_subset(name, ['A'])
            self.assertEqual(cls.subsets, ['ONLY_B'])
        with self.assertRaises(ValueError):
            cls.add_subset('UNKNOWN', ['MISSING'])
        frozen = simple_class(mutable=False)
        frozen.add_subset('ONLY_A', ['A'])
        self.assertEqual(list(frozen.ONLY_A), [(1, 'a')])

    def test_later_additions_to_a_parent(self):
        parent = simple_class()
        parent.add_choices(EARLY=Choice(5, 'early'))
        parent.add_subset('EARLY_ONLY', ['EARLY'])
        child = make_class({}, bases=(parent,))
        self.assertEqual(child.EARLY, 5)
        self.assertEqual(child.subsets, ['EARLY_ONLY'])
        self.assertEqual(list(child.EARLY_ONLY), [(5, 'early')])
        parent.add_choices(ARCHIVED=Choice(9, 'archived'))
        self.assertFalse(hasattr(child, 'ARCHIVED'))
        self.assertEqual(list(child), [(1, 'a'), (5, 'early')])
        child.add_choices(ARCHIVED=Choice(10, 'archived'))
        self.assertEqual(child.ARCHIVED, 10)
        self.assertEqual(parent.ARCHIVED, 9)

    def test_lookup_continues_in_the_mro(self):
        class Mixin:
            @classmethod
            def helper(cls):
                return 'helper'
        first = make_class({'X': Choice(1, 'x')}, name='First')
        second = make_class({'K': Choice(2, 'k')}, name='Second')
        combined = make_class({}, bases=(first, second, Mixin), name='Combined')
        first.add_choices(helper=Choice(5, 'h'))
        first.add_subset('K', ['X'])
        self.assertEqual(combined.helper(), 'helper')
        self.assertEqual(combined.K, 2)

    def test_choices_built_from_data(self):
        data = [('A', 1, 'a'), ('B', 2, 'b')]
        cls = make_class({})
        cls.add_choices(**{c: Choice(v, d) for c, v, d in data})
        self.assertEqual(list(cls), [(1, 'a'), (2, 'b')])


class DjangoTestCase(unittest.TestCase):

    def setUp(self):
        django.setup()

    def test_model_fields(self):
        field = models.IntegerField(choices=STATES, default=STATES.ONLINE)
        self.assertEqual(field.choices, [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])
        self.assertEqual(field.clean(2, None), 2)
        with self.assertRaises(ValidationError):
            field.clean(9, None)
        subset_field = models.IntegerField(choices=WITH_SUBSETS.NOT_ONLINE)
        self.assertEqual(subset_field.choices, [(2, 'Draft'), (3, 'Offline')])

    def test_form_class_with_choices_class(self):
        class StateForm(forms.Form):
            state = forms.ChoiceField(choices=STATES)
        for _ in range(2):
            self.assertTrue(StateForm(data={'state': '1'}).is_valid())
            self.assertFalse(StateForm(data={'state': '9'}).is_valid())
        self.assertEqual(StateForm().fields['state'].choices,
                         [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])

    def test_migration_serialization_is_the_same_as_with_choices(self):
        plain = Choices(('ONLINE', 1, 'Online'), ('DRAFT', 2, 'Draft'), ('OFFLINE', 3, 'Offline'))
        self.assertEqual(
            MigrationWriter.serialize(models.IntegerField(choices=STATES, default=STATES.ONLINE)),
            MigrationWriter.serialize(models.IntegerField(choices=plain, default=plain.ONLINE)),
        )

    def test_named_extended_choice_form_field(self):
        field = NamedExtendedChoiceFormField(STATES)
        self.assertEqual(field.clean('ONLINE'), 1)
        with self.assertRaises(ValidationError):
            field.clean('MISSING')
        with self.assertRaises(ValueError):
            NamedExtendedChoiceFormField([(1, 'a')])

    def test_templates(self):
        template = Engine().from_string(
            '{{ S.ONLINE }}|{{ S.ONLINE.display }}|{{ S.OFFLINE.icon }}|'
            '{% for v, d in S %}{{ v }}={{ d }},{% endfor %}|{{ S|length }}|'
            '{% if 2 in S %}in{% endif %}|{% for v, d in S.NOT_ONLINE %}{{ d }}{% endfor %}'
        )
        self.assertEqual(template.render(Context({'S': STATES})),
                         '1|Online|off|1=Online,2=Draft,3=Offline,|3|in|')
        self.assertEqual(template.render(Context({'S': WITH_SUBSETS})).split('|')[-1],
                         'DraftOffline')

    def test_lazy_displays_after_a_language_change(self):
        with translation.override('en'):
            class Lazy(ChoicesClass):
                YES = Choice(1, gettext_lazy('Yes'))
                NO = Choice(2, gettext_lazy('No'))
            self.assertTrue(Lazy.has_display('Yes'))
        with translation.override('fr'):
            self.assertEqual(str(Lazy.YES.display), 'Oui')
            self.assertEqual(Lazy.for_display('Non').value, 2)
            self.assertFalse(Lazy.has_display('Yes'))
        with translation.override('en'):
            self.assertEqual(Lazy.for_display('Yes').value, 1)

    def test_pickle(self):
        self.assertIs(pickle.loads(pickle.dumps(STATES)), STATES)
        value = pickle.loads(pickle.dumps(STATES.OFFLINE))
        self.assertEqual(value, 3)
        self.assertEqual(value.display, 'Offline')
        self.assertEqual(value.icon, 'off')
        self.assertEqual(pickle.loads(pickle.dumps(STATES.for_constant('ONLINE'))),
                         STATES.for_constant('ONLINE'))
        self.assertEqual(list(pickle.loads(pickle.dumps(WITH_SUBSETS.NOT_ONLINE))),
                         [(2, 'Draft'), (3, 'Offline')])


class FinalFixesTestCase(unittest.TestCase):

    def test_conflicting_subset_replaced_by_a_non_subset(self):
        class P(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')
            S = Subset(A)

        class P3(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')
            S = Subset(B)
        with self.assertRaisesRegex(ValueError, 'with a `Subset` in the body'):
            class NoBody(P, P3):
                pass
        with self.assertRaisesRegex(ValueError, 'already defined in a parent class'):
            class WithChoice(P, P3):
                S = Choice(9, 's')
        with self.assertRaisesRegex(ValueError, 'already defined in a parent class'):
            make_class({'S': 5}, bases=(P, P3))

    def test_content_errors_name_the_class(self):
        class Other(ChoicesClass):
            X = Choice(1, 'x')
        with self.assertRaisesRegex(ValueError, 'subset "SUB" of STATES2'):
            make_class({'A': Choice(1, 'a'), 'SUB': Subset(Other.X)}, name='STATES2')
        with self.assertRaisesRegex(ValueError, 'subset "SUB" of STATES2'):
            make_class({'A': Choice(1, 'a'), 'SUB': Subset(Choice(2, 'b'))}, name='STATES2')
        with self.assertRaisesRegex(TypeError, 'subset "SUB" of STATES2'):
            make_class({'A': Choice(1, 'a'), 'SUB': Subset(5.5)}, name='STATES2')

        class Q1(ChoicesClass):
            A = Choice(1, 'a')

        class Q2(ChoicesClass):
            A = Choice(2, 'a')
        with self.assertRaisesRegex(ValueError, 'STATES3.*Q1.*Q2'):
            make_class({}, bases=(Q1, Q2), name='STATES3')

        class R1(ChoicesClass):
            A = Choice(1, 'a')

        class R2(ChoicesClass):
            A = Subset()
        with self.assertRaisesRegex(ValueError, 'R1.*R2.*STATES3'):
            make_class({}, bases=(R1, R2), name='STATES3')
        with self.assertRaisesRegex(ValueError, r'In the choices class "STATES4": .*same name'):
            make_class({'A': Choice(1, 'a'), 'B': Choice(1, 'b')}, name='STATES4')

    def test_add_choices_duplicate_value_names_the_class(self):
        klass = simple_class()
        with self.assertRaisesRegex(ValueError, r'In the choices class "Generated": '):
            klass.add_choices(B=Choice(1, 'b'))
        klass.add_choices(C=Choice(5, 'c'))  # the class is still mutable
        self.assertEqual(klass.C, 5)

    def test_test_classes_do_not_shadow_the_old_tests(self):
        import ast
        import pathlib
        import sys
        old_tests = pathlib.Path(__file__).with_name('tests.py')
        tree = ast.parse(old_tests.read_text(encoding='utf-8'))
        old_names = {
            node.name for node in tree.body if isinstance(node, (ast.ClassDef, ast.FunctionDef))
        }
        module = sys.modules[__name__]
        own_names = {
            name for name, obj in vars(module).items()
            if not name.startswith('_') and getattr(obj, '__module__', None) == module.__name__
        }
        self.assertEqual(old_names & own_names, set())


if __name__ == '__main__':
    unittest.main()
