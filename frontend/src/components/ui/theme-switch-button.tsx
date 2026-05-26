'use client'

import * as React from 'react'
import { Moon, Sun } from 'lucide-react'

import { cn } from '@/lib/utils'
import { useTheme } from '@/context/ThemeContext'

interface ThemeSwitchProps {
    className?: string
}

export function ThemeSwitch({ className = '' }: ThemeSwitchProps) {
    const { theme, toggleTheme } = useTheme()

    return (
        <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className={cn(
                'relative flex h-8 w-8 items-center justify-center overflow-hidden rounded-full text-foreground transition-opacity hover:opacity-80',
                className,
            )}
        >
            <Sun
                className={cn(
                    'absolute h-5 w-5 transition-all duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)]',
                    theme === 'light'
                        ? 'translate-y-0 scale-100 opacity-100'
                        : 'translate-y-5 scale-50 opacity-0',
                )}
            />
            <Moon
                className={cn(
                    'absolute h-5 w-5 transition-all duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)]',
                    theme === 'dark'
                        ? 'translate-y-0 scale-100 opacity-100'
                        : 'translate-y-5 scale-50 opacity-0',
                )}
            />
        </button>
    )
}
