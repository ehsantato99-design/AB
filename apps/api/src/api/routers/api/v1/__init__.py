"""Versioned routes for the app's own users; the platform's gateway decides who reaches them."""

from fastapi import params

dependencies: tuple[params.Depends, ...] = ()
