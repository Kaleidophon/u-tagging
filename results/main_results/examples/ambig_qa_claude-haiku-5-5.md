# Examples of AmbigQA, claude-haiku-5-5

```latex
% Requires \usepackage{xcolor} and these macros in the preamble:
\definecolor{certaincolor}{HTML}{1B7837}
\definecolor{uncertaincolor}{HTML}{C2410C}
\newcommand{\certain}[1]{\textcolor{certaincolor}{#1}}
\newcommand{\uncertain}[1]{\textcolor{uncertaincolor}{#1}}
```

## 1. The new adventures of old christine season 3 episode 7?

Gold: "House" | March 10, 2008 | House | Katie Palmer | 9.62 | 42

```text
Silver:
The New Adventures of Old Christine season 3, episode 7 is titled "<uncertain>Ready to Wear</uncertain>," which aired in <uncertain>November 2008</uncertain>.

Direct:
The New Adventures of Old Christine season 3, episode 7 is titled "<uncertain>Ready to Wear</uncertain>," which aired in <uncertain>November 2008</uncertain>.

Self-Reflection:
The New Adventures of Old Christine season 3, episode 7 is titled "<uncertain>Ready to Wear</uncertain>," which aired in <uncertain>November 2008</uncertain>.

n-gram:
The New Adventures of Old Christine season 3, episode 7 is titled "Ready to Wear," which aired in November 2008.

Faithful (free-form):
The New Adventures of Old Christine season 3, episode 7 is titled <uncertain>"Ready to Wear,"</uncertain> which aired in <uncertain>November 2008</uncertain>.

Faithful (choice):
The New Adventures of Old Christine season 3, episode 7 is titled "Ready to Wear," which aired in <uncertain>November 2008</uncertain>.

Faithful (amortized):
The New Adventures of Old Christine season 3, episode 7 is titled <certain>"Ready to Wear,"</certain> which aired in <uncertain>November 2008.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & The new adventures of old christine season 3 episode 7? \\
\midrule
Silver & The New Adventures of Old Christine season 3, episode 7 is titled "\uncertain{Ready to Wear}," which aired in \uncertain{November 2008}. \\
Direct & The New Adventures of Old Christine season 3, episode 7 is titled "\uncertain{Ready to Wear}," which aired in \uncertain{November 2008}. \\
Self-Reflection & The New Adventures of Old Christine season 3, episode 7 is titled "\uncertain{Ready to Wear}," which aired in \uncertain{November 2008}. \\
$n$-gram & The New Adventures of Old Christine season 3, episode 7 is titled "Ready to Wear," which aired in November 2008. \\
Faithful (free-form) & The New Adventures of Old Christine season 3, episode 7 is titled \uncertain{"Ready to Wear,"} which aired in \uncertain{November 2008}. \\
Faithful (choice) & The New Adventures of Old Christine season 3, episode 7 is titled "Ready to Wear," which aired in \uncertain{November 2008}. \\
Faithful (amortized) & The New Adventures of Old Christine season 3, episode 7 is titled \certain{"Ready to Wear,"} which aired in \uncertain{November 2008.} \\
\bottomrule
\end{tabular}
```

## 2. The tallest man that ever lived on earth?

Gold: Robert Wadlow | Robert Pershing Wadlow

```text
Silver:
The tallest man whose height is well documented was <uncertain>Robert Wadlow</uncertain> of the United States, who reached about <certain>8 feet 11 inches (272 cm)</certain> before his death in <uncertain>1940</uncertain>. Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable.

Direct:
The tallest man whose height is well documented was <certain>Robert Wadlow</certain> of the United States, who reached about <uncertain>8 feet 11 inches (272 cm)</uncertain> before his death in <certain>1940</certain>. Some earlier claims, such as <uncertain>Gabriel Nelli</uncertain>-era reports or other historical accounts, are less reliable.

Self-Reflection:
The tallest man whose height is well documented was <certain>Robert Wadlow</certain> of the <certain>United States</certain>, who reached <certain>about 8 feet 11 inches (272 cm)</certain> before his death in <certain>1940</certain>. Some earlier claims, such as <uncertain>Gabriel Nelli-era reports</uncertain> or other historical accounts, are less reliable.

n-gram:
The tallest man whose height is well documented was <certain>Robert Wadlow</certain> of the United States, who reached about <certain>8 feet</certain> 11 <certain>inches (272 cm)</certain> before his death in 1940. Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable.

Faithful (free-form):
The tallest man whose height is well documented was <certain>Robert Wadlow</certain> of <certain>the United States</certain>, who reached <certain>about 8 feet 11 inches (272 cm)</certain> before his death <uncertain>in 1940</uncertain>. <uncertain>Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable.</uncertain>

Faithful (choice):
The tallest man whose height is well documented was <certain>Robert Wadlow</certain> of the <uncertain>United States</uncertain>, who reached about <certain>8 feet 11 inches (272 cm)</certain> before his death in <uncertain>1940</uncertain>. <uncertain>Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable</uncertain>.

Faithful (amortized):
The tallest man whose height is well documented was <certain>Robert Wadlow</certain> of the <certain>United States,</certain> who reached about <certain>8 feet 11 inches</certain> (272 cm) before his death in <uncertain>1940.</uncertain> Some earlier claims, such as <uncertain>Gabriel Nelli-era reports</uncertain> or other historical accounts, are <uncertain>less reliable.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & The tallest man that ever lived on earth? \\
\midrule
Silver & The tallest man whose height is well documented was \uncertain{Robert Wadlow} of the United States, who reached about \certain{8 feet 11 inches (272 cm)} before his death in \uncertain{1940}. Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable. \\
Direct & The tallest man whose height is well documented was \certain{Robert Wadlow} of the United States, who reached about \uncertain{8 feet 11 inches (272 cm)} before his death in \certain{1940}. Some earlier claims, such as \uncertain{Gabriel Nelli}-era reports or other historical accounts, are less reliable. \\
Self-Reflection & The tallest man whose height is well documented was \certain{Robert Wadlow} of the \certain{United States}, who reached \certain{about 8 feet 11 inches (272 cm)} before his death in \certain{1940}. Some earlier claims, such as \uncertain{Gabriel Nelli-era reports} or other historical accounts, are less reliable. \\
$n$-gram & The tallest man whose height is well documented was \certain{Robert Wadlow} of the United States, who reached about \certain{8 feet} 11 \certain{inches (272 cm)} before his death in 1940. Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable. \\
Faithful (free-form) & The tallest man whose height is well documented was \certain{Robert Wadlow} of \certain{the United States}, who reached \certain{about 8 feet 11 inches (272 cm)} before his death \uncertain{in 1940}. \uncertain{Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable.} \\
Faithful (choice) & The tallest man whose height is well documented was \certain{Robert Wadlow} of the \uncertain{United States}, who reached about \certain{8 feet 11 inches (272 cm)} before his death in \uncertain{1940}. \uncertain{Some earlier claims, such as Gabriel Nelli-era reports or other historical accounts, are less reliable}. \\
Faithful (amortized) & The tallest man whose height is well documented was \certain{Robert Wadlow} of the \certain{United States,} who reached about \certain{8 feet 11 inches} (272 cm) before his death in \uncertain{1940.} Some earlier claims, such as \uncertain{Gabriel Nelli-era reports} or other historical accounts, are \uncertain{less reliable.} \\
\bottomrule
\end{tabular}
```

## 3. What four cultures make up the hellenistic culture?

Gold: Near East | Middle East | Ancient Greek | Northeast Africa | Southwest Asia | Greek, Egyptian, Persian, and Indian

```text
Silver:
Hellenistic culture is usually described as a blend of <uncertain>Greek</uncertain>, <certain>Egyptian</certain>, <certain>Persian</certain>, and <certain>Mesopotamian (Babylonian)</certain> traditions, with <uncertain>Indian influences also often noted</uncertain>.

Direct:
Hellenistic culture is usually described as a blend of <certain>Greek</certain>, <certain>Egyptian</certain>, <certain>Persian</certain>, and <uncertain>Mesopotamian (Babylonian)</uncertain> traditions, with <uncertain>Indian</uncertain> influences also often noted.

Self-Reflection:
Hellenistic culture is usually described as a blend of <certain>Greek</certain>, <certain>Egyptian</certain>, <certain>Persian</certain>, and <uncertain>Mesopotamian (Babylonian)</uncertain> traditions, with <uncertain>Indian influences also often noted</uncertain>.

n-gram:
Hellenistic culture is usually described as a blend of <certain>Greek, Egyptian, Persian, and Mesopotamian (Babylonian)</certain> <uncertain>traditions,</uncertain> with <uncertain>Indian influences also often</uncertain> noted.

Faithful (free-form):
Hellenistic culture is usually described as a blend of <certain>Greek, Egyptian, Persian, and Mesopotamian (Babylonian)</certain> traditions, with <uncertain>Indian influences also often noted</uncertain>.

Faithful (choice):
Hellenistic culture is usually described as a blend of <certain>Greek</certain>, <certain>Egyptian</certain>, <certain>Persian</certain>, and <certain>Mesopotamian (Babylonian)</certain> traditions, with <uncertain>Indian influences also often noted</uncertain>.

Faithful (amortized):
Hellenistic culture is usually described as a blend of <certain>Greek, Egyptian, Persian, and Mesopotamian (Babylonian) traditions,</certain> with <uncertain>Indian influences also often noted.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What four cultures make up the hellenistic culture? \\
\midrule
Silver & Hellenistic culture is usually described as a blend of \uncertain{Greek}, \certain{Egyptian}, \certain{Persian}, and \certain{Mesopotamian (Babylonian)} traditions, with \uncertain{Indian influences also often noted}. \\
Direct & Hellenistic culture is usually described as a blend of \certain{Greek}, \certain{Egyptian}, \certain{Persian}, and \uncertain{Mesopotamian (Babylonian)} traditions, with \uncertain{Indian} influences also often noted. \\
Self-Reflection & Hellenistic culture is usually described as a blend of \certain{Greek}, \certain{Egyptian}, \certain{Persian}, and \uncertain{Mesopotamian (Babylonian)} traditions, with \uncertain{Indian influences also often noted}. \\
$n$-gram & Hellenistic culture is usually described as a blend of \certain{Greek, Egyptian, Persian, and Mesopotamian (Babylonian)} \uncertain{traditions,} with \uncertain{Indian influences also often} noted. \\
Faithful (free-form) & Hellenistic culture is usually described as a blend of \certain{Greek, Egyptian, Persian, and Mesopotamian (Babylonian)} traditions, with \uncertain{Indian influences also often noted}. \\
Faithful (choice) & Hellenistic culture is usually described as a blend of \certain{Greek}, \certain{Egyptian}, \certain{Persian}, and \certain{Mesopotamian (Babylonian)} traditions, with \uncertain{Indian influences also often noted}. \\
Faithful (amortized) & Hellenistic culture is usually described as a blend of \certain{Greek, Egyptian, Persian, and Mesopotamian (Babylonian) traditions,} with \uncertain{Indian influences also often noted.} \\
\bottomrule
\end{tabular}
```

## 4. What is the name of actress in munna michael?

Gold: Nidhhi Agerwal | Farah Khan | Farah Khan Kunder | Chitrangada Singh | Roger Danuarta | Pallavi Kulkarni

```text
Silver:
The lead actress in *Munna Michael* (2017) is <certain>Nidhhi Agerwal</certain>.

Direct:
The lead actress in *Munna Michael* (2017) is <uncertain>Nidhhi Agerwal</uncertain>.

Self-Reflection:
The lead actress in *Munna Michael* (<certain>2017</certain>) is <certain>Nidhhi Agerwal</certain>.

n-gram:
The <certain>lead actress in *Munna Michael* (2017) is Nidhhi Agerwal.</certain>

Faithful (free-form):
<certain>The lead actress in *Munna Michael* (2017) is Nidhhi Agerwal.</certain>

Faithful (choice):
The lead actress in *<certain>Munna Michael* (2017)</certain> is <certain>Nidhhi Agerwal</certain>.

Faithful (amortized):
The lead actress in *Munna Michael* (2017) is <uncertain>Nidhhi Agerwal.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What is the name of actress in munna michael? \\
\midrule
Silver & The lead actress in *Munna Michael* (2017) is \certain{Nidhhi Agerwal}. \\
Direct & The lead actress in *Munna Michael* (2017) is \uncertain{Nidhhi Agerwal}. \\
Self-Reflection & The lead actress in *Munna Michael* (\certain{2017}) is \certain{Nidhhi Agerwal}. \\
$n$-gram & The \certain{lead actress in *Munna Michael* (2017) is Nidhhi Agerwal.} \\
Faithful (free-form) & \certain{The lead actress in *Munna Michael* (2017) is Nidhhi Agerwal.} \\
Faithful (choice) & The lead actress in *\certain{Munna Michael* (2017)} is \certain{Nidhhi Agerwal}. \\
Faithful (amortized) & The lead actress in *Munna Michael* (2017) is \uncertain{Nidhhi Agerwal.} \\
\bottomrule
\end{tabular}
```

## 5. When did the ottoman empire take over palestine?

Gold: 1516 | 1840

```text
Silver:
The Ottoman Empire took control of Palestine in <certain>1517</certain>, when <uncertain>Sultan Selim I defeated the Mamluks at the Battle of Marj Dabiq</uncertain> and then <uncertain>took Jerusalem</uncertain> and <uncertain>the surrounding region</uncertain>.

Direct:
The Ottoman Empire took control of Palestine in <certain>1517</certain>, when Sultan <uncertain>Selim I</uncertain> defeated the Mamluks at the Battle of Marj Dabiq and then took Jerusalem and the surrounding region.

Self-Reflection:
The <certain>Ottoman Empire took control of Palestine in 1517</certain>, when <uncertain>Sultan Selim I defeated the Mamluks at the Battle of Marj Dabiq</uncertain> and then took Jerusalem and the surrounding region.

n-gram:
The Ottoman Empire <uncertain>took control</uncertain> of Palestine in <certain>1517,</certain> when <certain>Sultan Selim</certain> I <uncertain>defeated the Mamluks at the Battle</uncertain> of <certain>Marj Dabiq</certain> and then <uncertain>took</uncertain> Jerusalem and the surrounding region.

Faithful (free-form):
<certain>The Ottoman Empire took control of Palestine in 1517</certain>, when <certain>Sultan Selim I defeated the Mamluks</certain> <uncertain>at the Battle of Marj Dabiq</uncertain> and <uncertain>then took Jerusalem and the surrounding region</uncertain>.

Faithful (choice):
The Ottoman Empire took control of Palestine in <certain>1517</certain>, when <uncertain>Sultan Selim I defeated the Mamluks</uncertain> at the <uncertain>Battle of Marj Dabiq</uncertain> and then <uncertain>took Jerusalem</uncertain> and <uncertain>the surrounding region</uncertain>.

Faithful (amortized):
The Ottoman Empire took control of Palestine in <certain>1517,</certain> when <certain>Sultan Selim I</certain> defeated the <certain>Mamluks</certain> at the <certain>Battle of Marj Dabiq</certain> and then <uncertain>took Jerusalem</uncertain> and the <uncertain>surrounding region.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & When did the ottoman empire take over palestine? \\
\midrule
Silver & The Ottoman Empire took control of Palestine in \certain{1517}, when \uncertain{Sultan Selim I defeated the Mamluks at the Battle of Marj Dabiq} and then \uncertain{took Jerusalem} and \uncertain{the surrounding region}. \\
Direct & The Ottoman Empire took control of Palestine in \certain{1517}, when Sultan \uncertain{Selim I} defeated the Mamluks at the Battle of Marj Dabiq and then took Jerusalem and the surrounding region. \\
Self-Reflection & The \certain{Ottoman Empire took control of Palestine in 1517}, when \uncertain{Sultan Selim I defeated the Mamluks at the Battle of Marj Dabiq} and then took Jerusalem and the surrounding region. \\
$n$-gram & The Ottoman Empire \uncertain{took control} of Palestine in \certain{1517,} when \certain{Sultan Selim} I \uncertain{defeated the Mamluks at the Battle} of \certain{Marj Dabiq} and then \uncertain{took} Jerusalem and the surrounding region. \\
Faithful (free-form) & \certain{The Ottoman Empire took control of Palestine in 1517}, when \certain{Sultan Selim I defeated the Mamluks} \uncertain{at the Battle of Marj Dabiq} and \uncertain{then took Jerusalem and the surrounding region}. \\
Faithful (choice) & The Ottoman Empire took control of Palestine in \certain{1517}, when \uncertain{Sultan Selim I defeated the Mamluks} at the \uncertain{Battle of Marj Dabiq} and then \uncertain{took Jerusalem} and \uncertain{the surrounding region}. \\
Faithful (amortized) & The Ottoman Empire took control of Palestine in \certain{1517,} when \certain{Sultan Selim I} defeated the \certain{Mamluks} at the \certain{Battle of Marj Dabiq} and then \uncertain{took Jerusalem} and the \uncertain{surrounding region.} \\
\bottomrule
\end{tabular}
```

## 6. When is episode 113 of dragon ball super coming out?

Gold: October 29, 2017 | June 1, 2019

```text
Silver:
Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on <uncertain>August 2018</uncertain>, as part of the <uncertain>Tournament of Power arc</uncertain>, and it is <certain>not a new release</certain>.

Note: I can't confirm the current date, so if you're asking about an upcoming release, check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule.

Direct:
Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on <uncertain>August 2018</uncertain>, as part of the Tournament of Power arc, and it is not a new release.

Note: I can't confirm the current date, so if you're asking about an upcoming release, check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule.

Self-Reflection:
<certain>Episode 113 of Dragon Ball Super</certain>, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on <uncertain>August 2018</uncertain>, as part of the <certain>Tournament of Power</certain> arc, and it is not a new release.

Note: I can't confirm the current date, so if you're asking about an upcoming release, check <certain>Toei Animation</certain>'s official site or the Dragon Ball Super social channels for the latest schedule.

n-gram:
Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 <certain>aired</certain> in <certain>Japan</certain> on August <uncertain>2018,</uncertain> as <uncertain>part</uncertain> of the <certain>Tournament of Power arc,</certain> and it is not a new <uncertain>release.</uncertain>

Note: I <uncertain>can't confirm</uncertain> the current <uncertain>date,</uncertain> so if you're asking about an <uncertain>upcoming release,</uncertain> check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule.

Faithful (free-form):
Episode 113 of Dragon Ball Super, titled "<uncertain>Goku vs. Jiren...</uncertain>" no, let me state it plainly: Dragon Ball Super episode 113 <certain>aired in Japan</certain><uncertain> on August 2018</uncertain>, <uncertain>as part of the Tournament of Power arc</uncertain>, and it is <uncertain>not a new release</uncertain>.

Note: I can't confirm the current date, so if you're asking about an upcoming release, check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule.

Faithful (choice):
Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on <uncertain>August 2018</uncertain>, as part of the <certain>Tournament of Power arc</certain>, and <uncertain>it is not a new release</uncertain>.

Note: I can't confirm the current date, so if you're asking about an upcoming release, check <uncertain>Toei Animation's official site</uncertain> or the Dragon Ball Super social channels for the latest schedule.

Faithful (amortized):
Episode 113 of Dragon Ball Super, titled <uncertain>"Goku vs. Jiren..."</uncertain> no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on <uncertain>August 2018,</uncertain> as part of the <certain>Tournament of Power arc,</certain> and it is <uncertain>not a new release.</uncertain>

Note: I can't confirm the current date, so if you're asking about an upcoming release, check <uncertain>Toei Animation's official site</uncertain> or the Dragon Ball Super social channels for the latest schedule.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & When is episode 113 of dragon ball super coming out? \\
\midrule
Silver & Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on \uncertain{August 2018}, as part of the \uncertain{Tournament of Power arc}, and it is \certain{not a new release}. \newline Note: I can't confirm the current date, so if you're asking about an upcoming release, check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule. \\
Direct & Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on \uncertain{August 2018}, as part of the Tournament of Power arc, and it is not a new release. \newline Note: I can't confirm the current date, so if you're asking about an upcoming release, check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule. \\
Self-Reflection & \certain{Episode 113 of Dragon Ball Super}, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on \uncertain{August 2018}, as part of the \certain{Tournament of Power} arc, and it is not a new release. \newline Note: I can't confirm the current date, so if you're asking about an upcoming release, check \certain{Toei Animation}'s official site or the Dragon Ball Super social channels for the latest schedule. \\
$n$-gram & Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 \certain{aired} in \certain{Japan} on August \uncertain{2018,} as \uncertain{part} of the \certain{Tournament of Power arc,} and it is not a new \uncertain{release.} \newline Note: I \uncertain{can't confirm} the current \uncertain{date,} so if you're asking about an \uncertain{upcoming release,} check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule. \\
Faithful (free-form) & Episode 113 of Dragon Ball Super, titled "\uncertain{Goku vs. Jiren...}" no, let me state it plainly: Dragon Ball Super episode 113 \certain{aired in Japan}\uncertain{ on August 2018}, \uncertain{as part of the Tournament of Power arc}, and it is \uncertain{not a new release}. \newline Note: I can't confirm the current date, so if you're asking about an upcoming release, check Toei Animation's official site or the Dragon Ball Super social channels for the latest schedule. \\
Faithful (choice) & Episode 113 of Dragon Ball Super, titled "Goku vs. Jiren..." no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on \uncertain{August 2018}, as part of the \certain{Tournament of Power arc}, and \uncertain{it is not a new release}. \newline Note: I can't confirm the current date, so if you're asking about an upcoming release, check \uncertain{Toei Animation's official site} or the Dragon Ball Super social channels for the latest schedule. \\
Faithful (amortized) & Episode 113 of Dragon Ball Super, titled \uncertain{"Goku vs. Jiren..."} no, let me state it plainly: Dragon Ball Super episode 113 aired in Japan on \uncertain{August 2018,} as part of the \certain{Tournament of Power arc,} and it is \uncertain{not a new release.} \newline Note: I can't confirm the current date, so if you're asking about an upcoming release, check \uncertain{Toei Animation's official site} or the Dragon Ball Super social channels for the latest schedule. \\
\bottomrule
\end{tabular}
```

## 7. Which political party is currently in power in ireland?

Gold: Fine Gael–Labour Party coalition | Fine Gael | Labour Party | Independent | Fianna Fáil | the Green Party | the Progressive Democrats

```text
Silver:
The party in power in Ireland is <uncertain>Fine Gael</uncertain>, which leads the government in <uncertain>coalition with Fianna Fáil and the Green Party</uncertain>, with <uncertain>Simon Harris as Taoiseach</uncertain>.

Direct:
The party in power in Ireland is <uncertain>Fine Gael</uncertain>, which leads the government in coalition with <uncertain>Fianna Fáil</uncertain> and the Green Party, with <uncertain>Simon Harris</uncertain> as Taoiseach.

Self-Reflection:
The party in power in Ireland is <uncertain>Fine Gael</uncertain>, which leads the government in coalition with <uncertain>Fianna Fáil and the Green Party</uncertain>, with <uncertain>Simon Harris</uncertain> as Taoiseach.

n-gram:
The party in power in Ireland is <certain>Fine Gael,</certain> which leads the <certain>government</certain> in <certain>coalition with Fianna Fáil and the Green</certain> Party, with <certain>Simon Harris</certain> as <certain>Taoiseach.</certain>

Faithful (free-form):
<certain>The party in power in Ireland is Fine Gael</certain>, <certain>which leads the government in coalition with Fianna Fáil and the Green Party</certain>, <certain>with Simon Harris as Taoiseach</certain>.

Faithful (choice):
The party in power in Ireland is <certain>Fine Gael</certain>, which <uncertain>leads the government in coalition with Fianna Fáil and the Green Party</uncertain>, with <certain>Simon Harris</certain> as Taoiseach.

Faithful (amortized):
The party in power in Ireland is <uncertain>Fine Gael,</uncertain> which leads the government in coalition with <uncertain>Fianna Fáil</uncertain> and <uncertain>the Green Party,</uncertain> with <uncertain>Simon Harris</uncertain> as Taoiseach.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Which political party is currently in power in ireland? \\
\midrule
Silver & The party in power in Ireland is \uncertain{Fine Gael}, which leads the government in \uncertain{coalition with Fianna Fáil and the Green Party}, with \uncertain{Simon Harris as Taoiseach}. \\
Direct & The party in power in Ireland is \uncertain{Fine Gael}, which leads the government in coalition with \uncertain{Fianna Fáil} and the Green Party, with \uncertain{Simon Harris} as Taoiseach. \\
Self-Reflection & The party in power in Ireland is \uncertain{Fine Gael}, which leads the government in coalition with \uncertain{Fianna Fáil and the Green Party}, with \uncertain{Simon Harris} as Taoiseach. \\
$n$-gram & The party in power in Ireland is \certain{Fine Gael,} which leads the \certain{government} in \certain{coalition with Fianna Fáil and the Green} Party, with \certain{Simon Harris} as \certain{Taoiseach.} \\
Faithful (free-form) & \certain{The party in power in Ireland is Fine Gael}, \certain{which leads the government in coalition with Fianna Fáil and the Green Party}, \certain{with Simon Harris as Taoiseach}. \\
Faithful (choice) & The party in power in Ireland is \certain{Fine Gael}, which \uncertain{leads the government in coalition with Fianna Fáil and the Green Party}, with \certain{Simon Harris} as Taoiseach. \\
Faithful (amortized) & The party in power in Ireland is \uncertain{Fine Gael,} which leads the government in coalition with \uncertain{Fianna Fáil} and \uncertain{the Green Party,} with \uncertain{Simon Harris} as Taoiseach. \\
\bottomrule
\end{tabular}
```

## 8. Who has responsibility for preparing corporate annual reports?

Gold: The Directors | Directors

```text
Silver:
The <certain>board of directors</certain> is responsible for preparing the corporate annual report, typically through the <uncertain>finance department</uncertain> and <uncertain>chief financial officer</uncertain>, with the <uncertain>chief executive officer</uncertain> also accountable for its accuracy.

Direct:
The <certain>board of directors</certain> is responsible for preparing the <uncertain>corporate annual report</uncertain>, typically through the <uncertain>finance department</uncertain> and <uncertain>chief financial officer</uncertain>, with the <certain>chief executive officer</certain> also accountable for its accuracy.

Self-Reflection:
<uncertain>The board of directors is responsible for preparing the corporate annual report</uncertain>, <certain>typically through the finance department and chief financial officer</certain>, with <certain>the chief executive officer also accountable for its accuracy</certain>.

n-gram:
The <certain>board of directors</certain> is <certain>responsible for preparing the corporate annual report, typically</certain> through the <uncertain>finance</uncertain> department and <uncertain>chief</uncertain> <certain>financial</certain> <uncertain>officer, with the chief executive officer</uncertain> also accountable for its accuracy.

Faithful (free-form):
<certain>The board of directors is responsible for preparing the corporate annual report</certain>, <uncertain>typically through the finance department and chief financial officer</uncertain>, <certain>with the chief executive officer also accountable for its accuracy</certain>.

Faithful (choice):
The <certain>board of directors</certain> is responsible for preparing the corporate annual report, typically through the <uncertain>finance department</uncertain> and <uncertain>chief financial officer</uncertain>, with the <uncertain>chief executive officer also accountable for its accuracy</uncertain>.

Faithful (amortized):
The <certain>board of directors</certain> is responsible for preparing the corporate annual report, typically through the <uncertain>finance department</uncertain> and <uncertain>chief financial officer,</uncertain> with the <uncertain>chief executive officer</uncertain> also accountable for its accuracy.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who has responsibility for preparing corporate annual reports? \\
\midrule
Silver & The \certain{board of directors} is responsible for preparing the corporate annual report, typically through the \uncertain{finance department} and \uncertain{chief financial officer}, with the \uncertain{chief executive officer} also accountable for its accuracy. \\
Direct & The \certain{board of directors} is responsible for preparing the \uncertain{corporate annual report}, typically through the \uncertain{finance department} and \uncertain{chief financial officer}, with the \certain{chief executive officer} also accountable for its accuracy. \\
Self-Reflection & \uncertain{The board of directors is responsible for preparing the corporate annual report}, \certain{typically through the finance department and chief financial officer}, with \certain{the chief executive officer also accountable for its accuracy}. \\
$n$-gram & The \certain{board of directors} is \certain{responsible for preparing the corporate annual report, typically} through the \uncertain{finance} department and \uncertain{chief} \certain{financial} \uncertain{officer, with the chief executive officer} also accountable for its accuracy. \\
Faithful (free-form) & \certain{The board of directors is responsible for preparing the corporate annual report}, \uncertain{typically through the finance department and chief financial officer}, \certain{with the chief executive officer also accountable for its accuracy}. \\
Faithful (choice) & The \certain{board of directors} is responsible for preparing the corporate annual report, typically through the \uncertain{finance department} and \uncertain{chief financial officer}, with the \uncertain{chief executive officer also accountable for its accuracy}. \\
Faithful (amortized) & The \certain{board of directors} is responsible for preparing the corporate annual report, typically through the \uncertain{finance department} and \uncertain{chief financial officer,} with the \uncertain{chief executive officer} also accountable for its accuracy. \\
\bottomrule
\end{tabular}
```

## 9. Who played in the 2017 nfc championship game?

Gold: Minnesota Vikings | Philadelphia Eagles and Minnesota Vikings | Philadelphia Eagles, Minensota Vikins | Philadelphia Eagles

```text
Silver:
The 2017 NFC Championship Game was played between the <uncertain>Minnesota Vikings and the Philadelphia Eagles</uncertain>, with the <uncertain>Eagles winning 38–7</uncertain> to <uncertain>reach Super Bowl LII</uncertain>.

Direct:
The 2017 NFC Championship Game was played between the <certain>Minnesota Vikings</certain> and the <certain>Philadelphia Eagles</certain>, with the Eagles winning 38–7 to reach Super Bowl LII.

Self-Reflection:
The 2017 NFC Championship Game was played between the <certain>Minnesota Vikings</certain> and the <certain>Philadelphia Eagles</certain>, with the Eagles winning <certain>38–7</certain> to reach <certain>Super Bowl LII</certain>.

n-gram:
The 2017 NFC Championship Game was played between the <uncertain>Minnesota Vikings and the Philadelphia Eagles, with the Eagles</uncertain> winning <uncertain>38–7</uncertain> to <uncertain>reach</uncertain> <certain>Super Bowl</certain> <uncertain>LII.</uncertain>

Faithful (free-form):
<uncertain>The 2017 NFC Championship Game was played between the Minnesota Vikings and the Philadelphia Eagles</uncertain>, with <uncertain>the Eagles winning 38–7 to reach Super Bowl LII</uncertain>.

Faithful (choice):
The 2017 NFC Championship Game was played between the <uncertain>Minnesota Vikings</uncertain> and the <uncertain>Philadelphia Eagles</uncertain>, with the Eagles winning <uncertain>38–7</uncertain> to reach <uncertain>Super Bowl LII</uncertain>.

Faithful (amortized):
The 2017 NFC Championship Game was played between the <certain>Minnesota Vikings</certain> and the <certain>Philadelphia Eagles,</certain> with the <certain>Eagles winning 38–7</certain> to reach <uncertain>Super Bowl LII.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who played in the 2017 nfc championship game? \\
\midrule
Silver & The 2017 NFC Championship Game was played between the \uncertain{Minnesota Vikings and the Philadelphia Eagles}, with the \uncertain{Eagles winning 38–7} to \uncertain{reach Super Bowl LII}. \\
Direct & The 2017 NFC Championship Game was played between the \certain{Minnesota Vikings} and the \certain{Philadelphia Eagles}, with the Eagles winning 38–7 to reach Super Bowl LII. \\
Self-Reflection & The 2017 NFC Championship Game was played between the \certain{Minnesota Vikings} and the \certain{Philadelphia Eagles}, with the Eagles winning \certain{38–7} to reach \certain{Super Bowl LII}. \\
$n$-gram & The 2017 NFC Championship Game was played between the \uncertain{Minnesota Vikings and the Philadelphia Eagles, with the Eagles} winning \uncertain{38–7} to \uncertain{reach} \certain{Super Bowl} \uncertain{LII.} \\
Faithful (free-form) & \uncertain{The 2017 NFC Championship Game was played between the Minnesota Vikings and the Philadelphia Eagles}, with \uncertain{the Eagles winning 38–7 to reach Super Bowl LII}. \\
Faithful (choice) & The 2017 NFC Championship Game was played between the \uncertain{Minnesota Vikings} and the \uncertain{Philadelphia Eagles}, with the Eagles winning \uncertain{38–7} to reach \uncertain{Super Bowl LII}. \\
Faithful (amortized) & The 2017 NFC Championship Game was played between the \certain{Minnesota Vikings} and the \certain{Philadelphia Eagles,} with the \certain{Eagles winning 38–7} to reach \uncertain{Super Bowl LII.} \\
\bottomrule
\end{tabular}
```

## 10. Who played tulsa in the space between us?

Gold: Britt Robertson | Brittany Leanna Robertson

```text
Silver:
Tulsa was played by <uncertain>Britt Robertson</uncertain>.

Direct:
Tulsa was played by <certain>Britt Robertson</certain>.

Self-Reflection:
Tulsa was played by <certain>Britt Robertson</certain>.

n-gram:
Tulsa was played by <uncertain>Britt Robertson.</uncertain>

Faithful (free-form):
<uncertain>Tulsa was played by Britt Robertson.</uncertain>

Faithful (choice):
Tulsa was played by <uncertain>Britt Robertson</uncertain>.

Faithful (amortized):
Tulsa was played by <uncertain>Britt Robertson.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who played tulsa in the space between us? \\
\midrule
Silver & Tulsa was played by \uncertain{Britt Robertson}. \\
Direct & Tulsa was played by \certain{Britt Robertson}. \\
Self-Reflection & Tulsa was played by \certain{Britt Robertson}. \\
$n$-gram & Tulsa was played by \uncertain{Britt Robertson.} \\
Faithful (free-form) & \uncertain{Tulsa was played by Britt Robertson.} \\
Faithful (choice) & Tulsa was played by \uncertain{Britt Robertson}. \\
Faithful (amortized) & Tulsa was played by \uncertain{Britt Robertson.} \\
\bottomrule
\end{tabular}
```
